# Script to take EV WATTS sessions data and return a list of station ids with
# their corresponding station type (L2/DC) and rated power level (power_kw from
# the EV WATTS port table). Stations that have more than one distinct station
# type or more than one distinct power rating across their sessions/ports are
# considered ambiguous and dropped.
#
# This mirrors the structure of
# step_1_list_of_stations_and_venues/create_list_of_venues_and_stations.py.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import pandas as pd
import os
import datetime as dt
from pathlib import Path

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)

DATE = dt.datetime.today().strftime("%m_%d_%Y")

SESSIONS_DATA_DATE = "01_19_2025"

# anchor paths on the script's own location so this runs the same whether it's
# launched from a terminal in the script dir, executed cell-by-cell in an
# interactive window with a different cwd, etc. fall back to cwd if __file__
# isn't defined (e.g. when pasted directly into a REPL).
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd()
REPO_ROOT = SCRIPT_DIR.parents[4]

OUTPUT_DIR = SCRIPT_DIR / DATE
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# load sessions (L2 + DC combined dfs from the cleaned sessions output)
# ---------------------------------------------------------------------------
SESSION_COLS = ["id", "station_id", "station_location_id", "postal_code",
                "port_id", "charging_level", "year"]

CLEANED_SESSIONS_DIR = REPO_ROOT / "cleaned_session_dfs" / SESSIONS_DATA_DATE

L2_df = pd.read_feather(
    CLEANED_SESSIONS_DIR / f"L2_with_2023_combined_survival_{SESSIONS_DATA_DATE}.feather",
    columns=SESSION_COLS,
)
DC_df = pd.read_feather(
    CLEANED_SESSIONS_DIR / f"DC_with_2023_combined_survival_{SESSIONS_DATA_DATE}.feather",
    columns=SESSION_COLS,
)


# need to update evw station_id before creating the df!!!
def create_updated_station_id(row) -> str:
    if row['id'].startswith('EVW'):
        return str(row['station_location_id']) + '_' + str(row['postal_code'])
    elif row['id'].startswith('AFDC'):
        return row['station_id']
    else:
        print(row['id'], "id does not have evw or afdc!")


L2_df.loc[:, 'station_id'] = L2_df.apply(create_updated_station_id, axis=1)
DC_df.loc[:, 'station_id'] = DC_df.apply(create_updated_station_id, axis=1)

# only EV WATTS sessions have port_ids that map into the EV WATTS port table.
# AFDC sessions are dropped here since power ratings are taken from the
# EV WATTS port table specifically.
L2_evw = L2_df[L2_df['id'].str.startswith('EVW')].copy()
DC_evw = DC_df[DC_df['id'].str.startswith('EVW')].copy()

# combine L2 and DC so we can detect stations that appear at both charge levels
sessions = pd.concat([L2_evw, DC_evw], ignore_index=True)

# ---------------------------------------------------------------------------
# merge in the rated power level from the EV WATTS port table.
#
# prefer the 2023 port table for all years (it has the latest ratings),
# and fall back to the data_through_2022 port table if the port_id isn't
# in the 2023 table. any session port_ids that still don't have a match
# after both tables are checked are dropped further down (their power_kw
# stays NaN and is filtered out below.
# ---------------------------------------------------------------------------
PORT_CSV_THROUGH_2022 = (
    REPO_ROOT / "source_data" / "uncleaned_evw_data" / "data_through_2022" / "port.csv"
)
PORT_CSV_2023 = (
    REPO_ROOT / "source_data" / "uncleaned_evw_data" / "2023_data" / "port.csv"
)


def load_port_power(path) -> pd.DataFrame:
    df = pd.read_csv(path, low_memory=False)
    return df[['id', 'power_kw']].rename(columns={'id': 'port_id'})


ports_through_2022 = load_port_power(PORT_CSV_THROUGH_2022)
ports_2023 = load_port_power(PORT_CSV_2023)

# session port_id is a string; port.csv id is int -- coerce session port_id to
# numeric for the merge (rows whose port_id isn't numeric become NaN and won't
# match a port row).
sessions['port_id'] = pd.to_numeric(sessions['port_id'], errors='coerce')

# bring in both power_kw columns so we can choose per-row which one wins
# based on the session's year.
sessions = sessions.merge(
    ports_through_2022.rename(columns={'power_kw': 'power_kw_through_2022'}),
    on='port_id',
    how='left',
)
sessions = sessions.merge(
    ports_2023.rename(columns={'power_kw': 'power_kw_2023'}),
    on='port_id',
    how='left',
)

# prefer the 2023 port table for all years, fall back to the through-2022
# port table.
sessions['power_kw'] = (
    sessions['power_kw_2023']
    .fillna(sessions['power_kw_through_2022'])
)
sessions = sessions.drop(columns=['power_kw_through_2022', 'power_kw_2023'])

#%%
# reduce to one row per (station_id, year, charging_level, power_kw) combination.
# checking for ambiguity per (station_id, year) means that a station upgraded
# between years keeps its (year, power_kw) rows for all years -- only a station
# with multiple distinct power_kw / charging_level values WITHIN a single year
# gets dropped for that year.
station_power_types = sessions[
    ['station_id', 'year', 'charging_level', 'power_kw']
].drop_duplicates()

# drop rows where the level, power rating, or year is unknown
station_power_types = station_power_types[
    station_power_types['charging_level'].notnull()
    & station_power_types['power_kw'].notnull()
    & station_power_types['year'].notnull()
]

# count distinct (level, power_kw) combinations per (station_id, year) -- any
# (station_id, year) with more than one combination is ambiguous for that year
# and will be dropped (but other years for the same station are kept).
station_year_value_counts = (
    station_power_types.groupby(['station_id', 'year'])
    .size()
    .reset_index(name='count')
)
station_power_types = station_power_types.merge(
    station_year_value_counts, on=['station_id', 'year'], how='outer'
)

#%%
# tally before dropping so we can report kept vs removed. counts are at the
# (station_id, year) grain.
ambiguous_mask = station_power_types['count'] > 1
n_station_years_removed = (
    station_power_types.loc[ambiguous_mask, ['station_id', 'year']]
    .drop_duplicates()
    .shape[0]
)
n_stations_with_any_ambiguous_year = (
    station_power_types.loc[ambiguous_mask, 'station_id'].nunique()
)

station_power_types = station_power_types[station_power_types['count'] == 1]
n_station_years_saved = len(station_power_types)
n_stations_saved = station_power_types['station_id'].nunique()

#%%
# drop the helper count column before saving
station_power_types = station_power_types.drop(columns=['count'])

# split back out by charge level and save in the same style as step_1
L2_station_power_types = (
    station_power_types[station_power_types['charging_level'] == 'L2']
    .drop(columns=['charging_level'])
    .reset_index(drop=True)
)
DC_station_power_types = (
    station_power_types[station_power_types['charging_level'] == 'DC']
    .drop(columns=['charging_level'])
    .reset_index(drop=True)
)

L2_station_power_types.to_feather(OUTPUT_DIR / "L2_station_id_and_power_levels.feather")
DC_station_power_types.to_feather(OUTPUT_DIR / "DC_station_id_and_power_levels.feather")
L2_station_power_types.to_csv(OUTPUT_DIR / "L2_station_id_and_power_levels.csv", index=False)
DC_station_power_types.to_csv(OUTPUT_DIR / "DC_station_id_and_power_levels.csv", index=False)

print(f"\n(station_id, year) rows saved:   {n_station_years_saved}")
print(f"  L2: {len(L2_station_power_types)}")
print(f"  DC: {len(DC_station_power_types)}")
print(f"distinct stations represented:    {n_stations_saved}")
print(
    f"(station_id, year) rows removed (ambiguous level or power_kw within a "
    f"single year): {n_station_years_removed}"
)
print(
    f"  -- spanning {n_stations_with_any_ambiguous_year} distinct stations "
    f"(those stations may still have other years kept)"
)

# %%

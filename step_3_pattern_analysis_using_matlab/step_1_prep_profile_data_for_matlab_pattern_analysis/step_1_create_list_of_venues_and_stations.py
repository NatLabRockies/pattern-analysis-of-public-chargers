# Script for creating a station_id -> venue type lookup from the cleaned L2
# sessions data. EVW station_ids are first updated to
# station_location_id + postal_code (matching step_2_daily_profile_creation/),
# then stations with no venue, a venue outside the configured list, or more
# than one venue are dropped. Output is written to
# step_1_list_of_stations_and_venues/<today>/L2_station_id_and_venues.feather.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import pandas as pd
import datetime as dt
from pathlib import Path

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

DATE = dt.datetime.today().strftime("%m_%d_%Y")

SESSIONS_DATA_DATE = "01_19_2025"

# anchor paths on the script's own location; fall back to cwd if __file__
# isn't defined (e.g. when pasted directly into a REPL).
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd()
REPO_ROOT = SCRIPT_DIR.parents[1]

OUTPUT_DIR = SCRIPT_DIR / "step_1_list_of_stations_and_venues" / DATE
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

venues = ["Business", "Retail", "Med. or Educ.", "Govt. Office", "Parking", "Leisure", "Hotel", "Fleet", "Travel", "Private Housing"]

L2_df = pd.read_feather(
    REPO_ROOT / "cleaned_session_dfs" / SESSIONS_DATA_DATE
    / f"L2_with_2023_combined_survival_{SESSIONS_DATA_DATE}.feather"
)

# updating EVW station_id to station_location_id + postal_code so it matches
# the station_ids used in the daily profile data
def create_updated_station_id(row) -> str:
    if row['id'].startswith('EVW'):
        return str(row['station_location_id']) + '_' + str(row['postal_code'])
    elif row['id'].startswith('AFDC'):
        return row['station_id']
    else:
        print(row['id'], "id does not have evw or afdc!")

L2_df.loc[:, 'station_id'] = L2_df.apply(create_updated_station_id, axis=1)
    

#%%
L2_station_venue_types = L2_df[['station_id', 'venue']].drop_duplicates()

# getting rid of rows with null venue types
L2_station_venue_types = L2_station_venue_types[L2_station_venue_types['venue'].notnull()]

# getting rid of venue types not in specified list
L2_station_venue_types = L2_station_venue_types[L2_station_venue_types['venue'].isin(venues)]

# getting df showing number of times each station_id shows up within the station_id/venue type pairings
# (if more that once, this means that more than one venue type is associated with station_id -- in which
# case the station_id needs to be dropped)
L2_station_value_counts = L2_station_venue_types['station_id'].value_counts().to_frame().reset_index()

L2_station_venue_types = L2_station_venue_types.merge(L2_station_value_counts, left_on = "station_id", right_on = "station_id", how = "outer")

#%%
# dropping all station_ids that have more than one venue type (only a couple)
L2_station_venue_types = L2_station_venue_types[L2_station_venue_types['count'] == 1]

#%%
# getting rid of the station_id frequency column before saving final df
L2_station_venue_types = L2_station_venue_types.drop(columns=['count'])

L2_station_venue_types.to_feather(OUTPUT_DIR / "L2_station_id_and_venues.feather")

# %%

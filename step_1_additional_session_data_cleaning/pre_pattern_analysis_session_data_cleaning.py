"""
@Author: Robin Steuteville
Objective: Script for for additional pattern analysis cleaning of sessions data
    (prior to reorganizing for pattern analysis)
Date: November 2026
Contact: Robin.Steuteville@nlr.gov
"""

#%%
from pathlib import Path
from pre_pattern_analysis_session_data_cleaning_utilities import *

# anchor paths on the script's own location so this runs the same whether it's
# launched from a terminal in the script dir, executed cell-by-cell in an
# interactive window with a different cwd, etc. fall back to cwd if __file__
# isn't defined (e.g. when pasted directly into a REPL).
try:
    SCRIPT_DIR = Path(__file__).resolve().parent
except NameError:
    SCRIPT_DIR = Path.cwd()
REPO_ROOT = SCRIPT_DIR.parents[1]

#viewing all output rows in panda
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

EVW_PORT_ID_DF_FILE = REPO_ROOT / "source_data" / "uncleaned_evw_data" / "data_through_2022" / "port.csv"
EVW_PORT_ID_DF_FILE_2023 = REPO_ROOT / "source_data" / "uncleaned_evw_data" / "2023_data" / "port.csv"
L2_DF_FILE = REPO_ROOT / "cleaned_session_dfs" / "01_19_2025" / "L2_with_2023_combined_survival_01_19_2025.feather"
DC_DF_FILE = REPO_ROOT / "cleaned_session_dfs" / "01_19_2025" / "DC_with_2023_combined_survival_01_19_2025.feather"

#%%
# getting rid of port_id/station_id combos that aren't in either port_id file
L2_df = pd.read_feather(L2_DF_FILE)
DC_df = pd.read_feather(DC_DF_FILE)
# some null values aren't recognized by all the pandas functions, so this changes them into values that are recognized as null by isnull() etc.
L2_df = L2_df.fillna(pd.NA)
DC_df = DC_df.fillna(pd.NA)
port_id_df = pd.read_csv(EVW_PORT_ID_DF_FILE).drop_duplicates()
port_id_df_2023 = pd.read_csv(EVW_PORT_ID_DF_FILE_2023).drop_duplicates()
port_id_df = pd.concat([port_id_df, port_id_df_2023]).drop_duplicates()[[ID, STATION_ID]].drop_duplicates()
L2_df[PORT_ID] = L2_df[PORT_ID].astype(str)
DC_df[PORT_ID] = DC_df[PORT_ID].astype(str)
port_id_df[PORT_ID] = port_id_df[ID].astype(str)
port_id_df[STATION_ID] = port_id_df[STATION_ID].astype(str).apply(add_evw)
port_id_df = port_id_df[[PORT_ID, STATION_ID]]

# Per-station count of distinct port_ids registered in EVW's port.csv. This is
# used downstream as a *floor* on the number of physical ports at the station
# (along with the max number of unique port_ids actually observed in sessions
# on a single day). Only EVW sessions get a value here; AFDC sessions will be
# left as NaN by the left-merge below since AFDC stations are not in port.csv.
evw_port_counts = (
    port_id_df.groupby(STATION_ID)[PORT_ID]
    .nunique()
    .rename(EVW_PORT_COUNT_FROM_CSV)
    .reset_index()
)


L2_df_updated = L2_df.merge(port_id_df, on = PORT_ID, how = 'outer')
L2_df_updated = L2_df_updated[L2_df_updated[CONNECTED_MINS].notnull()]
DC_df_updated = DC_df.merge(port_id_df, on = PORT_ID, how = 'outer')
DC_df_updated = DC_df_updated[DC_df_updated[CONNECTED_MINS].notnull()] 
L2_df_updated = L2_df_updated[(L2_df_updated['station_id_x'] == L2_df_updated['station_id_y']) | (L2_df_updated['station_id_y'].isnull())]
DC_df_updated = DC_df_updated[(DC_df_updated['station_id_x'] == DC_df_updated['station_id_y']) | (DC_df_updated['station_id_y'].isnull())]
L2_df_updated[STATION_ID] = L2_df_updated['station_id_x']
DC_df_updated[STATION_ID] = DC_df_updated['station_id_x']
L2_df_updated = L2_df_updated.drop(columns=['station_id_x', 'station_id_y'])
DC_df_updated = DC_df_updated.drop(columns=['station_id_x', 'station_id_y'])

# Attach per-station EVW port-count-from-csv. Left-merge keeps every session;
# AFDC station_ids won't be present in evw_port_counts so they stay NaN.
L2_df_updated = L2_df_updated.merge(evw_port_counts, on=STATION_ID, how='left')
DC_df_updated = DC_df_updated.merge(evw_port_counts, on=STATION_ID, how='left')

# TODO: here also add port_id for afdc data!

# prepping dataset to be merged with afdc station locator data
L2_df_updated[DATABASE_COLUMN] = L2_df_updated[ID].astype(str).apply(origin_database)
DC_df_updated[DATABASE_COLUMN] = DC_df_updated[ID].astype(str).apply(origin_database)

# creating old station id column (for now just exact copy of station id column)
# in order to keep info about old station_id when I change the new EVW station ids
L2_df_updated[OLD_STATION_ID_COLUMN] = L2_df_updated[STATION_ID]
DC_df_updated[OLD_STATION_ID_COLUMN] = DC_df_updated[STATION_ID]

L2_df_updated[LAT_LON] = L2_df_updated[LAT_COLUMN].round(5).astype(str) + "_" + L2_df_updated[LON_COLUMN].round(LAT_LON_DECIMAL_PLACES).astype(str)
L2_df_updated[ADDRESS_COLUMN] = L2_df_updated[ADDRESS_COLUMN].astype(str).apply(return_lowercase).apply(remove_extra_spaces)
L2_df_updated[ZIP_COLUMN] = L2_df_updated[ZIP_COLUMN].astype(str).apply(add_zero)
L2_df_updated[ADDRESS_ZIP] = L2_df_updated[ADDRESS_COLUMN].astype(str) + "_" + L2_df_updated[ZIP_COLUMN].astype(str)

DC_df_updated[LAT_LON] = DC_df_updated[LAT_COLUMN].round(5).astype(str) + "_" + DC_df_updated[LON_COLUMN].round(LAT_LON_DECIMAL_PLACES).astype(str)
DC_df_updated[ADDRESS_COLUMN] = DC_df_updated[ADDRESS_COLUMN].astype(str).apply(return_lowercase).apply(remove_extra_spaces)
DC_df_updated[ZIP_COLUMN] = DC_df_updated[ZIP_COLUMN].astype(str).apply(add_zero)
DC_df_updated[ADDRESS_ZIP] = DC_df_updated[ADDRESS_COLUMN].astype(str) + "_" + DC_df_updated[ZIP_COLUMN].astype(str)

# saving to feather files
output_dir = Path(MID_DATA_CREATION_DIR)
output_dir.mkdir(parents=True, exist_ok=True)
L2_df_updated.to_feather(output_dir / f"L2_df_pattern_analysis_{DATE}.feather")
DC_df_updated.to_feather(output_dir / f"DC_df_pattern_analysis_{DATE}.feather")

print("datasets saved!")


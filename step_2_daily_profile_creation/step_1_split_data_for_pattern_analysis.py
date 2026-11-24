### Script for breaking multi-day sessions into daily sessions
###
### Author: Robin Steuteville
### Contact: Robin.Steuteville@nlr.gov
### Date: November 2026

#%%
import warnings
warnings.simplefilter(action='ignore', category=FutureWarning)
################
import pandas as pd
from datetime import timedelta
import numpy as np
import datetime as dt
import os
import gc
from pathlib import Path 
import logging
import swifter

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

# Root directory holding the pattern-analysis data. Defaults to the repository
# root; override by setting the PATTERN_ANALYSIS_DATA_ROOT environment variable.
# Inputs are read from
#   <DATA_ROOT>/step_1_additional_session_data_cleaning/mid_creation_data/<MID_DATA_DATE>/
# and outputs are written to
#   <DATA_ROOT>/step_2_daily_profile_creation/output_split_session_data/<today>/
# Sessions are filtered to the year range [YEAR_RANGE_START, YEAR_RANGE_END]
# (inclusive).
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("PATTERN_ANALYSIS_DATA_ROOT", REPO_ROOT))
YEAR_RANGE_START = 2019
YEAR_RANGE_END = 2023
MID_DATA_DATE = "06_01_2026" # should match the date in the filename of the input feather files from step 1

################
# constants to use in script
## numbers
TIME_INCREMENT = 5
HOURS_0 = 0.
HOURS_24_NON_INCLUSIVE = 23.9999999
HOURS_24 = 24.
HOURS_48 = 48.
MINUTES_0 = 0.
MINUTES_60 = 60.
MINUTES_1440 = 1440.
SECONDS_60 = 60.
TIMES_IN_DAY =  np.arange(MINUTES_0, MINUTES_1440, TIME_INCREMENT).tolist()
TIMES_IN_DAY_STR = [str(time) for time in TIMES_IN_DAY]

CHARGING_MARKER = 1
CONNECTED_NOT_CHARGING_MARKER = 2
## column names
START_TIME_COLUMN = 'start_time'
END_TIME_COLUMN = 'end_time' # end time mod 24, so if session is not within 24 hour period (midnight to midnight), end time will still show as being within the 24 hour period
END_TIME_NO_MOD_COLUMN = 'end_time_no_mod' # column created to show end time including for multiple days long sessions, including sessions less than 24 hours in length, but containing midnight (NOT mod 24)
END_CHARGING_TIME_COLUMN = 'end_charging_time' # end charging time mod 24, so if charging portion of session is not within 24 hour period (midnight to midnight), end charging time will still show as being within the 24 hour period
END_CHARGING_TIME_NO_MOD_COLUMN = 'end_charging_time_no_mod' # column created to show end charging time including for multiple days long sessions, including sessions less than 24 hours in length, but containing midnight (NOT mod 24)
CONNECTED_MINS_COLUMN = 'connected_mins'
CHARGING_MINS_COLUMN = 'charging_mins'
START_DATE_COLUMN = 'start_date'
YEAR_COLUMN = 'year'
STATION_ID_COLUMN = 'station_id'
PORT_ID_COLUMN = 'port_id'
AFDC_PORT_ID_COLUMN = 'afdc_port_id'
FIRST_TIME = 'first_time'
LAST_TIME = 'last_time'
STATION_LOCATION_ID = 'station_location_id'
NO_PORTS = 'no_ports'
STATION_ID_COLUMN = 'station_id'
CITY = 'city'
ZIP = 'postal_code'
ID = 'id'

MID_DATA_CREATION_DIR = "mid_creation_data"

################
# function definitions  

# Checks given set of sessions (in the form of a dataframe) for overlaps. If
# overlaps between sessions are found, returns True. Otherwise, returns False.
def check_for_overlaps(df: pd.DataFrame) -> bool:
    for index, row in df.iterrows():
        #for each row, comparing it only with the rows that come afterwards --  
        #if any overlap found, immediately break and return
        for _index, comparison_row in df.loc[index:].iterrows():
            if (comparison_row[START_TIME_COLUMN] < row[START_TIME_COLUMN] and row[START_TIME_COLUMN] < comparison_row[END_TIME_COLUMN])\
                or (comparison_row[START_TIME_COLUMN] < row[END_TIME_COLUMN] and row[END_TIME_COLUMN] < comparison_row[END_TIME_COLUMN]):
                return True
    return False

def total_minutes(time):
    return (time.hour * 3600 + time.minute * 60 + time.second) / SECONDS_60

def test_if_row_needs_splitting(end_time_no_mod):
    if end_time_no_mod > HOURS_24 * MINUTES_60:
        return True
    else:
        return False

# function that takes a set of charging sessions (in the form of a Dataframe)
# and splits those sessions if they happen in multiple 24-hour (midnight to
# midnight) periods. Returns a dataframe containing the same information as the
# input dataframe, but with the split-up sessions replacing the non split-up
# sessions.
#
# This is a fully vectorized implementation: instead of iterating row-by-row
# and building Python dicts, the function constructs three "day slices"
# (day 0, day 1, day 2) from the rows that need splitting using numpy/pandas
# vector ops. This dramatically reduces both runtime and peak memory.
def split_multi_day_sessions(df: pd.DataFrame) -> pd.DataFrame:
    DAY = HOURS_24 * MINUTES_60         # 1440
    DAY2 = HOURS_48 * MINUTES_60        # 2880
    EOD = HOURS_24_NON_INCLUSIVE * MINUTES_60

    # Vectorized total_minutes (replaces per-row swifter.apply).
    st = df[START_TIME_COLUMN]
    if not pd.api.types.is_numeric_dtype(st):
        # Works for datetime.time, pd.Timestamp, or string "HH:MM:SS".
        td = pd.to_timedelta(st.astype(str))
        df[START_TIME_COLUMN] = (td.dt.total_seconds() / SECONDS_60).astype('float64')
        del td

    df[END_TIME_NO_MOD_COLUMN] = df[START_TIME_COLUMN] + df[CONNECTED_MINS_COLUMN]
    df[END_CHARGING_TIME_NO_MOD_COLUMN] = df[START_TIME_COLUMN] + df[CHARGING_MINS_COLUMN]
    df[END_TIME_COLUMN] = df[END_TIME_NO_MOD_COLUMN] % DAY
    df[END_CHARGING_TIME_COLUMN] = df[END_CHARGING_TIME_NO_MOD_COLUMN] % DAY

    needs_split = df[END_TIME_NO_MOD_COLUMN] > DAY
    unsplit = df.loc[~needs_split].copy()
    to_split = df.loc[needs_split].copy()
    del df
    gc.collect()

    if to_split.empty:
        return unsplit.reset_index(drop=True)

    # numpy views used for conditional logic across day slices.
    end_no_mod   = to_split[END_TIME_NO_MOD_COLUMN].to_numpy()
    end_chg_nm   = to_split[END_CHARGING_TIME_NO_MOD_COLUMN].to_numpy()
    start_time_v = to_split[START_TIME_COLUMN].to_numpy()
    end_time_mod = to_split[END_TIME_COLUMN].to_numpy()
    end_chg_mod  = to_split[END_CHARGING_TIME_COLUMN].to_numpy()
    needs_3      = end_no_mod > DAY2

    # ---- Day 0 (every split row): from original start_time to end of day. ----
    day0 = to_split.copy()
    day0[END_TIME_COLUMN] = EOD
    day0_connected = DAY - start_time_v
    day0[CONNECTED_MINS_COLUMN] = day0_connected
    charging_time_greater_than_eod0 = end_chg_nm >= DAY
    day0.loc[charging_time_greater_than_eod0, END_CHARGING_TIME_COLUMN] = EOD
    day0.loc[charging_time_greater_than_eod0, CHARGING_MINS_COLUMN] = day0_connected[charging_time_greater_than_eod0]

    # ---- Day 1 (every split row): full day for 3-day rows, partial for 2-day. ----
    day1 = to_split.copy()
    d1 = pd.to_datetime(day1[START_DATE_COLUMN]) + pd.Timedelta(days=1)
    day1[START_DATE_COLUMN] = d1.dt.strftime('%Y-%m-%d').to_numpy()
    day1[YEAR_COLUMN] = d1.dt.year.to_numpy()
    day1[START_TIME_COLUMN] = MINUTES_0
    day1[END_TIME_COLUMN]       = np.where(needs_3, EOD,          end_time_mod)
    day1[CONNECTED_MINS_COLUMN] = np.where(needs_3, MINUTES_1440, end_time_mod)

    new_end_chg_1 = end_chg_mod.copy()
    new_chg_min_1 = end_chg_mod.copy()
    two_day = ~needs_3
    # 2-day rows whose charging ended on day 0 -> zero out.
    m = two_day & (end_chg_nm <= DAY)
    new_end_chg_1[m] = MINUTES_0
    new_chg_min_1[m] = MINUTES_0
    # 3-day rows whose charging ended on day 0 -> zero out.
    m = needs_3 & (end_chg_nm <= DAY)
    new_end_chg_1[m] = MINUTES_0
    new_chg_min_1[m] = MINUTES_0
    # 3-day rows whose charging extends past day 1 -> full day of charging.
    m = needs_3 & (end_chg_nm > DAY2)
    new_end_chg_1[m] = EOD
    new_chg_min_1[m] = MINUTES_1440
    # Remaining cases keep end_chg_mod for both end_charging_time and charging_mins,
    # which is already the value in new_end_chg_1 / new_chg_min_1.
    day1[END_CHARGING_TIME_COLUMN] = new_end_chg_1
    day1[CHARGING_MINS_COLUMN]     = new_chg_min_1

    # ---- Day 2 (only 3-day rows): from midnight to end_time. ----
    day2 = to_split.loc[needs_3].copy()
    end_chg_nm_3  = end_chg_nm[needs_3]
    end_chg_mod_3 = end_chg_mod[needs_3]
    end_time_md_3 = end_time_mod[needs_3]
    d2 = pd.to_datetime(day2[START_DATE_COLUMN]) + pd.Timedelta(days=2)
    day2[START_DATE_COLUMN] = d2.dt.strftime('%Y-%m-%d').to_numpy()
    day2[YEAR_COLUMN] = d2.dt.year.to_numpy()
    day2[START_TIME_COLUMN] = MINUTES_0
    day2[CONNECTED_MINS_COLUMN] = end_time_md_3
    new_end_chg_2 = end_chg_mod_3.copy()
    new_end_chg_2[end_chg_nm_3 <= DAY2] = MINUTES_0
    day2[END_CHARGING_TIME_COLUMN] = new_end_chg_2
    day2[CHARGING_MINS_COLUMN]     = new_end_chg_2

    del to_split
    gc.collect()

    out = pd.concat([unsplit, day0, day1, day2], ignore_index=True, copy=False)
    del unsplit, day0, day1, day2
    gc.collect()
    return out

def create_updated_station_id(row) -> str:
    if row[ID].startswith('EVW'):
        return str(row[STATION_LOCATION_ID]) + '_' + str(row[ZIP])
    elif row[ID].startswith('AFDC'):
        return row[STATION_ID_COLUMN]
    
def determine_evw_or_afdc(id: str) -> str:
    if id.startswith('EVW'):
        return 'EVW'
    elif id.startswith('AFDC'):
        return 'AFDC'

# Function which takes a group of charging sessions (in dataframe form) and gets
# rid of any charging sessions that don't include charging minutes. Also creates
# a universal port_id column from the separate EVW and AFDC port id columns.
def prep_df_for_pattern_analysis(df: pd.DataFrame) -> pd.DataFrame:
    # only taking sessions that have information on the amount of time spent
    # charging.  
    # Note there are many sessions with charging minutes that are equal to
    # 0, likely because the null value was replaced with 0 rather than because there
    # were 0 charging minutes -- this is common in early years. For this reason
    # sessions with charging minutes that are listed as 0 are not included in this
    # analysis
    print('df pre_charging_mins_length', len(df))
    df = df[(df[CHARGING_MINS_COLUMN].notnull()) & (df[CHARGING_MINS_COLUMN]!=MINUTES_0)]
    print('df post_charging_mins_length', len(df))
    # creating column which says whether the data is EVW or AFDC
    df['original_df'] = df[ID].swifter.apply(determine_evw_or_afdc)
    df = df[(df['original_df'] == 'EVW') | (df['network_post_id'].notnull())]
    df[AFDC_PORT_ID_COLUMN] = df[STATION_ID_COLUMN].astype(object).astype(str) + "_" + df['network_post_id'].astype(str)
    # creating universal port_id from separate EVW and AFDC port ids
    df.loc[:, PORT_ID_COLUMN] = df[PORT_ID_COLUMN].astype('object').fillna(df[AFDC_PORT_ID_COLUMN].astype(str))
    df.loc[:, PORT_ID_COLUMN] = df[PORT_ID_COLUMN].astype(str)
    # dropping evw rows that don't have station_location_id
    df = df[(df['original_df'] == 'AFDC') | (df['station_location_id'].notnull())]
    df = df[(df['original_df'] == 'AFDC') | (df[ZIP].notnull())]
    # updating station_id so that for evw it uses station_location_id + zip
    df.loc[:, STATION_ID_COLUMN] = df.swifter.apply(create_updated_station_id, axis=1)
    return df  


# Downcast numeric columns to reduce memory footprint. Minute-of-day values
# (0..1440) and year values comfortably fit in float32/int16, which roughly
# halves the per-column memory.
def downcast_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
    float_cols = [
        CONNECTED_MINS_COLUMN,
        CHARGING_MINS_COLUMN,
        START_TIME_COLUMN,
        END_TIME_COLUMN,
        END_CHARGING_TIME_COLUMN,
        END_TIME_NO_MOD_COLUMN,
        END_CHARGING_TIME_NO_MOD_COLUMN,
    ]
    for c in float_cols:
        if c in df.columns and pd.api.types.is_numeric_dtype(df[c]):
            df[c] = pd.to_numeric(df[c], downcast='float')
    if YEAR_COLUMN in df.columns and pd.api.types.is_numeric_dtype(df[YEAR_COLUMN]):
        df[YEAR_COLUMN] = pd.to_numeric(df[YEAR_COLUMN], downcast='integer')
    return df


if __name__ == "__main__":
    # constants
    DATE = dt.datetime.today().strftime("%m_%d_%Y")
    BASIC_OUTPUT_DIR = os.path.join(
        DATA_ROOT, "step_2_daily_profile_creation", "output_split_session_data"
    ) + os.sep
    os.makedirs(BASIC_OUTPUT_DIR, exist_ok=True)
    OUTPUT_DIR = BASIC_OUTPUT_DIR + DATE + "/"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    # use much smaller L2 and DC datasets if Test set to True
    TEST = False
    TEST_FILE_NAME_ADD_ON = ""
    if TEST:
        TEST_FILE_NAME_ADD_ON = "test_"
    TIMEFRAME_TAG = f"{YEAR_RANGE_START}_through_{YEAR_RANGE_END}"
    L2_OUTPUT_FILE = "L2_pattern_analysis_df_" + TIMEFRAME_TAG + "_" + TEST_FILE_NAME_ADD_ON + DATE
    DC_OUTPUT_FILE = "DC_pattern_analysis_df_" + TIMEFRAME_TAG + "_" + TEST_FILE_NAME_ADD_ON + DATE

    # loading initial dataframes
    # Datasets produced by step_1_additional_session_data_cleaning/.
    MID_DATA_DIR = os.path.join(
        DATA_ROOT, "step_1_additional_session_data_cleaning", "mid_creation_data", MID_DATA_DATE
    )
    L2_df = pd.read_feather(os.path.join(MID_DATA_DIR, "L2_df_pattern_analysis_" + MID_DATA_DATE + ".feather"))
    DC_df = pd.read_feather(os.path.join(MID_DATA_DIR, "DC_df_pattern_analysis_" + MID_DATA_DATE + ".feather"))
    # Restrict to the configured year range (inclusive).
    L2_df = L2_df[(L2_df[YEAR_COLUMN] >= YEAR_RANGE_START) & (L2_df[YEAR_COLUMN] <= YEAR_RANGE_END)]
    DC_df = DC_df[(DC_df[YEAR_COLUMN] >= YEAR_RANGE_START) & (DC_df[YEAR_COLUMN] <= YEAR_RANGE_END)]
    print(f"Filtered to years {YEAR_RANGE_START}-{YEAR_RANGE_END} -- L2 rows: {len(L2_df)}, DC rows: {len(DC_df)}")
    if TEST:
        L2_df = L2_df.sample(n=20000, random_state = 3)
        DC_df = DC_df.sample(n=20000, random_state = 3)

    #%%
    # getting rid of sessions that don't have charging minutes and creating a
    # port_id column
    # creating start_time, end_time, and end_charging_time columns that are in float
    # form (0-24.0) in order to easily work with them
    # splitting up rows that are over multiple days (i.e., include 12am)
    #
    # To keep peak memory low we process each dataset (L2 / DC) one at a time
    # AND, within each dataset, process one year at a time. Per-year output
    # feathers are written to a "by_year" subfolder, then merged at the end
    # into a single combined feather for each dataset.
    pre_cleaning_lengths = {}
    post_cleaning_lengths = {}
    BY_YEAR_DIR = os.path.join(OUTPUT_DIR, "by_year")
    os.makedirs(BY_YEAR_DIR, exist_ok=True)

    dataset_specs = [('L2', 'L2_df'), ('DC', 'DC_df')]
    per_dataset_year_files = {df_name: {"pre_split": [], "post_split": []}
                              for df_name, _ in dataset_specs}

    for df_name, var_name in dataset_specs:
        full_df = locals()[var_name]
        # Remove the module-level reference so the only live reference is
        # `full_df`.
        if var_name == 'L2_df':
            del L2_df
        else:
            del DC_df
        gc.collect()

        pre_cleaning_lengths[df_name] = len(full_df)

        years = list(range(YEAR_RANGE_START, YEAR_RANGE_END + 1))

        running_post_clean_total = 0
        for yr in years:
            year_mask = full_df[YEAR_COLUMN] == yr
            df = full_df.loc[year_mask].copy()
            if df.empty:
                continue
            print(f"[{df_name}] year {yr}: starting with {len(df)} rows")

            df = prep_df_for_pattern_analysis(df)
            df = downcast_numeric_columns(df)

            pre_split_path = os.path.join(
                BY_YEAR_DIR,
                f"{df_name}_prepped_for_pattern_analysis_df_pre_session_split_"
                f"{yr}_{TEST_FILE_NAME_ADD_ON}{DATE}.feather",
            )
            df.reset_index(drop=True).to_feather(pre_split_path)
            per_dataset_year_files[df_name]["pre_split"].append(pre_split_path)
            print(f"[{df_name}] year {yr}: df is prepped ({len(df)} rows)")
            running_post_clean_total += len(df)

            df = split_multi_day_sessions(df)
            df = downcast_numeric_columns(df)

            post_split_path = os.path.join(
                BY_YEAR_DIR,
                f"{df_name}_prepped_for_pattern_analysis_df_post_session_split_"
                f"{yr}_{TEST_FILE_NAME_ADD_ON}{DATE}.feather",
            )
            df.reset_index(drop=True).to_feather(post_split_path)
            per_dataset_year_files[df_name]["post_split"].append(post_split_path)
            print(f"[{df_name}] year {yr}: multi-day sessions are split "
                  f"({len(df)} rows)")

            del df
            gc.collect()

        post_cleaning_lengths[df_name] = running_post_clean_total
        del full_df
        gc.collect()

    L2_df_lenth_pre_cleaning = pre_cleaning_lengths['L2']
    L2_df_lenth_post_cleaning = post_cleaning_lengths['L2']
    DC_df_lenth_pre_cleaning = pre_cleaning_lengths['DC']
    DC_df_lenth_post_cleaning = post_cleaning_lengths['DC']
    print("L2 df pre-cleaning lenth:", L2_df_lenth_pre_cleaning)
    print("L2 df post-cleaning lenth:", L2_df_lenth_post_cleaning)
    print("DC df pre-cleaning lenth:", DC_df_lenth_pre_cleaning)
    print("DC df post-cleaning lenth:", DC_df_lenth_post_cleaning)

    #%%
    # Merge per-year feathers into one combined feather per dataset (and per
    # stage: pre-split and post-split). Each merge is done one dataset at a
    # time so we never hold both L2 and DC in memory simultaneously.
    def _merge_year_feathers(paths, output_path):
        if not paths:
            print(f"  (no per-year files to merge for {output_path})")
            return
        frames = []
        for p in paths:
            frames.append(pd.read_feather(p))
        merged = pd.concat(frames, ignore_index=True, copy=False)
        del frames
        gc.collect()
        merged = downcast_numeric_columns(merged)
        merged.to_feather(output_path)
        print(f"  wrote {output_path} ({len(merged)} rows)")
        del merged
        gc.collect()

    for df_name, _ in dataset_specs:
        pre_out = os.path.join(
            OUTPUT_DIR,
            f"{df_name}_prepped_for_pattern_analysis_df_pre_session_split_"
            f"{TIMEFRAME_TAG}_{TEST_FILE_NAME_ADD_ON}{DATE}.feather",
        )
        post_out = os.path.join(
            OUTPUT_DIR,
            f"{df_name}_prepped_for_pattern_analysis_df_post_session_split_"
            f"{TIMEFRAME_TAG}_{TEST_FILE_NAME_ADD_ON}{DATE}.feather",
        )
        print(f"Merging per-year files for {df_name} (pre-split)...")
        _merge_year_feathers(per_dataset_year_files[df_name]["pre_split"], pre_out)
        print(f"Merging per-year files for {df_name} (post-split)...")
        _merge_year_feathers(per_dataset_year_files[df_name]["post_split"], post_out)
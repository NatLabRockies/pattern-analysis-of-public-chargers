### Script for creating L2 pattern analysis dataframes from the
### cleaned AFDC and EVW charging sessions data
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
import glob
import re
from pathlib import Path 
import logging
import swifter

# Root directory holding the pattern-analysis data. Defaults to the repository
# root; override by setting the PATTERN_ANALYSIS_DATA_ROOT environment variable.
# Inputs are read from the split-sessions output of step_1 for INPUT_DATE:
#   <DATA_ROOT>/step_2_daily_profile_creation/output_split_session_data/<INPUT_DATE>/
# and outputs are written to
#   <DATA_ROOT>/step_2_daily_profile_creation/output_pattern_analysis_df/<today>/
REPO_ROOT = Path(__file__).resolve().parents[1]
DATA_ROOT = Path(os.environ.get("PATTERN_ANALYSIS_DATA_ROOT", REPO_ROOT))
INPUT_DATE = "06_01_2026"

# Control which datasets to process
run_L2 = True
run_DC = True

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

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
EVW_PORT_COUNT_FROM_CSV_COLUMN = 'evw_port_count_from_csv'
PORT_NO_COLUMN = 'port_no'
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

N_BINS = len(TIMES_IN_DAY)  # 288 = 24h / 5min

# Checks an array of sessions (assumed sorted by start_time) for overlaps.
# Two half-open intervals [a_start, a_end) and [b_start, b_end) overlap iff
# a_start < b_end and b_start < a_end. Once sorted by start_time, an overlap
# exists iff any later session starts before the running max of prior ends --
# this correctly catches the "fully contained inside another" case as well.
def check_for_overlaps_arr(starts: np.ndarray, ends: np.ndarray) -> bool:
    n = len(starts)
    if n < 2:
        return False
    # starts is already sorted at the call site.
    return bool(np.any(starts[1:] < np.maximum.accumulate(ends)[:-1]))


def mark_session(profile_row: np.ndarray, start_t: float, end_t: float, end_chg_t: float) -> None:
    """Mark a single session into a 1-D profile array of length N_BINS.

    Bins are 5-minute slots indexed 0..N_BINS-1. To guarantee that any
    nonzero-length session covers at least one bin -- and to avoid the
    rounding collapse where a short session whose start and end round to
    the same 5-minute boundary leaves the profile row all zeros -- the
    start is floored to its bin and the end is ceiled to the next bin.
    Upstream cleaning already ensures every session is at least 5 minutes
    long, so this assigns exactly the bins the session touches. The
    connected-not-charging marker is written for [start_bin, end_bin);
    the charging marker overwrites it on [start_bin, end_charging_bin)
    (charging is always a subset of connected).
    """
    s = int(np.floor(start_t / TIME_INCREMENT))
    e = int(np.ceil(end_t / TIME_INCREMENT))
    if end_chg_t > start_t:
        c = int(np.ceil(end_chg_t / TIME_INCREMENT))
    else:
        # No charging portion -- don't mark any charging bins.
        c = s
    # clamp to valid range
    if s < 0:
        s = 0
    if e > N_BINS:
        e = N_BINS
    if c > N_BINS:
        c = N_BINS
    if e > s:
        profile_row[s:e] = CONNECTED_NOT_CHARGING_MARKER
    if c > s:
        profile_row[s:c] = CHARGING_MARKER


def create_pattern_analysis_df(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Creates pattern analysis df from sessions data.

    Args:
        df: dataframe containing sessions data

    Returns:
        tuple[pd.DataFrame, pd.DataFrame]
    """
    # Sort once globally by start_time so every per-group view is already in
    # chronological order. Then group by station/date in a single pass --
    # avoids the previous O(N) boolean scan per unique (station, date) combo.
    df_sorted = df.sort_values([STATION_ID_COLUMN, START_DATE_COLUMN, START_TIME_COLUMN], kind='mergesort')

    # ------------------------------------------------------------------
    # Compute a per-station port_no used as the cap on the number of
    # ports available for greedy session-packing. For EVW stations this
    # is max(port.csv-derived count, max-over-days of unique port_ids
    # observed in the sessions). For AFDC stations port.csv is unavailable
    # so it falls back to just the daily max. This corrects under-counts
    # when a given day only happens to use a subset of a station's ports.
    # ------------------------------------------------------------------
    daily_unique_ports = (
        df_sorted.groupby([STATION_ID_COLUMN, START_DATE_COLUMN])[PORT_ID_COLUMN]
        .nunique()
    )
    max_daily_unique_ports = daily_unique_ports.groupby(level=0).max()
    if EVW_PORT_COUNT_FROM_CSV_COLUMN in df_sorted.columns:
        # Use max in case multiple original station_ids collapsed onto the
        # same current station_id; their per-row csv counts then differ.
        csv_counts = df_sorted.groupby(STATION_ID_COLUMN)[EVW_PORT_COUNT_FROM_CSV_COLUMN].max()
        port_no_per_station = (
            pd.concat([max_daily_unique_ports, csv_counts], axis=1)
            .max(axis=1)
        )
    else:
        port_no_per_station = max_daily_unique_ports.astype(float)
    port_no_per_station = port_no_per_station.fillna(1).astype(int)
    # Attach port_no as a column on the sessions so downstream consumers
    # (and the output dataframe below) can read it directly.
    df_sorted[PORT_NO_COLUMN] = df_sorted[STATION_ID_COLUMN].map(port_no_per_station)

    # Output accumulators (built as plain Python lists / numpy arrays and
    # turned into a single DataFrame at the end).
    out_station_ids: list = []
    out_dates: list = [] 
    out_first: list = []
    out_last: list = []
    out_profiles: list = []  # list of 1-D int8 arrays of length N_BINS
    dropped_sessions_frames: list = []
    station_date_combos_dropped = 0
    sessions_dropped = 0
    # Backup counter for all-zero profile rows. With the floor/ceil binning
    # in mark_session and the >= 5 minute upstream session length guarantee,
    # this should always remain 0; track it anyway so any silent regression
    # is visible in the run output.
    all_zero_rows_filtered = 0

    needed_cols = [START_TIME_COLUMN, END_TIME_COLUMN, END_CHARGING_TIME_COLUMN, PORT_ID_COLUMN]

    for (station_id, date), group in df_sorted.groupby([STATION_ID_COLUMN, START_DATE_COLUMN], sort=False):
        # Pull just the needed columns once as numpy arrays -- much faster
        # than repeated pandas attribute access in inner loops.
        starts = group[START_TIME_COLUMN].to_numpy(dtype=float)
        ends = group[END_TIME_COLUMN].to_numpy(dtype=float)
        end_chgs = group[END_CHARGING_TIME_COLUMN].to_numpy(dtype=float)
        port_ids = group[PORT_ID_COLUMN].to_numpy()

        # Per-port overlap check (vectorized). If any port has overlapping
        # sessions, drop the entire station/date.
        overlaps = False
        # unique() preserves first-occurrence order, which is fine here.
        unique_ports = pd.unique(port_ids)
        for p in unique_ports:
            # sessions_for_this_port is a boolean list of the same length as starts/ends/port_ids, which is True
            # for sessions that are on the current port p and False for sessions that are not on the current port p
            sessions_for_this_port = (port_ids == p)
            if sessions_for_this_port.sum() < 2:
                continue
            if check_for_overlaps_arr(starts[sessions_for_this_port], ends[sessions_for_this_port]):
                overlaps = True
                break
        if overlaps:
            print(f'station {station_id} was dropped for date {date} due to overlapping sessions')
            station_date_combos_dropped += 1
            sessions_dropped += len(group)
            dropped_sessions_frames.append(group)
            continue

        # Greedy port packing: for each session in start-time order, place it
        # on the first port whose previous session ended at or before this
        # session's rounded start time; otherwise use a fresh port. The cap
        # is the station-level port_no (max of port.csv-derived count for
        # EVW and the maximum number of unique port_ids observed on any
        # single day at this station) -- not just today's distinct port
        # count -- so days that exercise a subset of the station's ports
        # are not falsely flagged as having too many concurrent sessions.
        n_ports = int(port_no_per_station.get(station_id, len(unique_ports)))
        if n_ports < len(unique_ports):
            n_ports = len(unique_ports)
        profiles = np.zeros((n_ports, N_BINS), dtype=np.int8)
        # NaN sentinels for "port not yet used".
        first_time = np.full(n_ports, np.nan)
        last_time = np.full(n_ports, np.nan)
        too_many_port_rows = False

        for k in range(len(starts)):
            st = starts[k]
            et = ends[k]
            ect = end_chgs[k]
            st_round = round(st)
            et_round = round(et)
            placed = False
            for p in range(n_ports):
                if np.isnan(first_time[p]):
                    first_time[p] = st_round
                    last_time[p] = et_round
                    mark_session(profiles[p], st, et, ect)
                    placed = True
                    break
                if last_time[p] <= st_round:
                    last_time[p] = et_round
                    mark_session(profiles[p], st, et, ect)
                    placed = True
                    break
            if not placed:
                print(f'station {station_id} on date {date} had more session port rows than it had number of ports, and therefore was dropped.')
                station_date_combos_dropped += 1
                sessions_dropped += len(group)
                dropped_sessions_frames.append(group)
                too_many_port_rows = True
                break
        if too_many_port_rows:
            continue

        # Emit one output row per port that actually received a session.
        # Backup guard: also drop any port whose profile row is all zeros
        # (none of the 5-minute bins were marked). The floor/ceil binning in
        # mark_session combined with the upstream >= 5 minute session length
        # guarantee should make this impossible, but we filter here anyway
        # so any future regression doesn't silently leak all-zero rows into
        # the matlab pattern analysis.
        for p in range(n_ports):
            if np.isnan(first_time[p]):
                continue
            if not profiles[p].any():
                all_zero_rows_filtered += 1
                continue
            out_station_ids.append(station_id)
            out_dates.append(date)
            out_first.append(first_time[p])
            out_last.append(last_time[p])
            out_profiles.append(profiles[p])

    # Build the result DataFrame once, from numpy arrays.
    if out_profiles:
        profile_matrix = np.vstack(out_profiles)
    else:
        profile_matrix = np.zeros((0, N_BINS), dtype=np.int8)
    daily_port_df = pd.DataFrame(profile_matrix, columns=TIMES_IN_DAY_STR)
    daily_port_df.insert(0, START_DATE_COLUMN, out_dates)
    daily_port_df.insert(0, STATION_ID_COLUMN, out_station_ids)
    daily_port_df[FIRST_TIME] = out_first
    daily_port_df[LAST_TIME] = out_last
    daily_port_df[PORT_NO_COLUMN] = daily_port_df[STATION_ID_COLUMN].map(port_no_per_station)

    if dropped_sessions_frames:
        dropped_sessions_df = pd.concat(dropped_sessions_frames, ignore_index=True)
    else:
        dropped_sessions_df = pd.DataFrame(columns=df.columns)

    print(f'Number of station_id/date combos dropped: {station_date_combos_dropped}')
    print(f'Number of sessions dropped: {sessions_dropped}')
    print(f'Number of all-zero profile rows filtered (backup guard): {all_zero_rows_filtered}')
    return daily_port_df, dropped_sessions_df


if __name__ == "__main__":
    # constants
    DATE = dt.datetime.today().strftime("%m_%d_%Y")
    BASIC_OUTPUT_DIR = os.path.join(
        DATA_ROOT, "step_2_daily_profile_creation", "output_pattern_analysis_df"
    ) + os.sep
    os.makedirs(BASIC_OUTPUT_DIR, exist_ok=True)
    OUTPUT_DIR = BASIC_OUTPUT_DIR + DATE + "/"
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    # use much smaller L2 and DC datasets if Test set to True
    TEST = False
    TEST_FILE_NAME_ADD_ON = ""
    if TEST:
        TEST_FILE_NAME_ADD_ON = "test_"

    # loading initial dataframes
    session_dfs = {}
    datasets_to_process = []
    if run_L2:
        datasets_to_process.append('L2')
    if run_DC:
        datasets_to_process.append('DC')
    
    # Use the split-sessions output from step_1 for the specified date.
    SPLIT_INPUT_DIR = os.path.join(
        DATA_ROOT, "step_2_daily_profile_creation",
        "output_split_session_data", INPUT_DATE,
    )
    if not os.path.isdir(SPLIT_INPUT_DIR):
        raise FileNotFoundError(
            f"Could not find split-session output dir: {SPLIT_INPUT_DIR}. "
            "Check INPUT_DATE / DATA_ROOT or run "
            "step_1_split_data_for_pattern_analysis.py first."
        )
    TIMEFRAME_TAG = None
    for df_name in datasets_to_process:
        matches = sorted(glob.glob(
            os.path.join(SPLIT_INPUT_DIR, df_name + "_prepped_for_pattern_analysis_df_post_session_split_*.feather")
        ))
        if not matches:
            raise FileNotFoundError(
                f"No {df_name} post-session-split feather found in {SPLIT_INPUT_DIR}."
            )
        input_path = matches[-1]
        print(f"Loading {df_name} sessions from {input_path}")
        session_dfs[df_name] = pd.read_feather(input_path)
        # Parse the TIMEFRAME_TAG out of the source filename so output names
        # carry the same year range / tag (e.g. "2019_through_2023").
        basename = os.path.basename(input_path)
        tag_match = re.match(
            rf"{df_name}_prepped_for_pattern_analysis_df_post_session_split_(.+?)_(?:test_)?\d{{2}}_\d{{2}}_\d{{4}}\.feather$",
            basename,
        )
        parsed_tag = tag_match.group(1) if tag_match else "local"
        if TIMEFRAME_TAG is None:
            TIMEFRAME_TAG = parsed_tag

    if TEST:
        for df_name in session_dfs:
            session_dfs[df_name] = session_dfs[df_name].sample(n=20000, random_state=3)

    #%%
    # getting rid of sessions that don't have charging minutes and creating a
    # port_id column  
    # creating start_time, end_time, and end_charging_time columns that are in float
    # form (0-24.0) in order to easily work with them  
    # splitting up rows that are over multiple days (i.e., include 12am)
    # Process datasets one at a time and drop references between them so
    # peak memory is bounded by a single dataset rather than holding both.
    for df_name in list(session_dfs):
        sessions_df = session_dfs.pop(df_name)
        output_file = df_name + "_pattern_analysis_df_" + TIMEFRAME_TAG + "_" + TEST_FILE_NAME_ADD_ON + DATE
        pattern_analysis_df, dropped_sessions_df = create_pattern_analysis_df(sessions_df)
        del sessions_df
        gc.collect()
        print(f"{df_name} pattern analysis dataset created!")
        pattern_analysis_df.to_feather(OUTPUT_DIR + output_file + '.feather')
        dropped_sessions_df.to_feather(OUTPUT_DIR + 'dropped_sessions_' + df_name + '_' + TIMEFRAME_TAG + "_" + TEST_FILE_NAME_ADD_ON + DATE + '.feather')
        del dropped_sessions_df
        del pattern_analysis_df
        gc.collect()
        print(f"{df_name} df saved!")
        
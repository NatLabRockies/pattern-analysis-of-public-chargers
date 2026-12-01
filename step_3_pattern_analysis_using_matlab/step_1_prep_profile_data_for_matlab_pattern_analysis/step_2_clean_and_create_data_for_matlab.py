# Script that takes the L2 daily profile data created in
# step_2_daily_profile_creation/step_2_create_pattern_analysis_df.py, attaches
# the per-station venue labels from step_1_create_list_of_venues_and_stations.py,
# splits it by venue, and saves it in a way that can be read into MATLAB for
# analysis.
#
# All-zero profile rows are filtered out upstream in
# step_2_create_pattern_analysis_df.py, so this script asserts that none are
# present and errors out if any are found. For each venue, a cleaned feather
# (with metadata columns) and a header/index-less CSV of the time-bin matrix
# (for MATLAB) are written. For all venues combined, only the cleaned feather
# is written.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import gc
import pathlib
import datetime as dt

import numpy as np
import pandas as pd

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)

# ---------------------------------------------------------------------------
# configuration
# ---------------------------------------------------------------------------
SCRIPT_DIR = pathlib.Path(__file__).parent.resolve()
REPO_ROOT = SCRIPT_DIR.parents[1]

# Date stamp on the L2 pattern-analysis df produced by
# step_2_daily_profile_creation/step_2_create_pattern_analysis_df.py
INPUT_DATE = "06_02_2026"
INPUT_TIMEFRAME = "2019_through_2023"  # part of the input file name

INPUT_DIR = (
    REPO_ROOT
    / "step_2_daily_profile_creation"
    / "output_pattern_analysis_df"
    / INPUT_DATE
)

# Venue mapping feather file (station_id -> venue) produced by
# step_1_create_list_of_venues_and_stations.py
VENUE_MAP_DATE = "06_01_2026"
VENUE_MAP_DIR = SCRIPT_DIR / "step_1_list_of_stations_and_venues" / VENUE_MAP_DATE

# Output directories. Outputs are split into two sibling subdirs under the
# script directory:
#   venue_data/<today>/        per-venue cleaned dfs + matlab-ready csvs
#   overall_data/<today>/      overall (not split) cleaned df
# Each is stamped with today's date so reruns don't overwrite prior output.
OUTPUT_DATE = dt.datetime.today().strftime("%m_%d_%Y")
OVERALL_OUTPUT_DIR = SCRIPT_DIR / "overall_data" / OUTPUT_DATE
OVERALL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
VENUE_OUTPUT_DIR = SCRIPT_DIR / "venue_data" / OUTPUT_DATE
VENUE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Columns in the input df that are NOT 5-minute time bins. port_no is
# emitted by step_2_create_pattern_analysis_df.py alongside the time bins; it
# must be listed here or it leaks into time_columns and (a) makes the all-zero
# row check a no-op (port_no is always >= 1) and (b) gets written as an
# extra trailing column in the matlab CSV.
NON_TIME_COLUMNS = ["station_id", "start_date", "first_time", "last_time", "port_no"]

# Venue labels as they appear in the station/venue feather file, mapped to the
# short names used in the output file names (and downstream in MATLAB)
VENUE_NAME_MAP = {
    "Business": "Business",
    "Retail": "Retail",
    "Med. or Educ.": "Med",
    "Govt. Office": "Govt",
    "Parking": "Parking",
    "Leisure": "Leisure",
    "Hotel": "Hotel",
    "Fleet": "Fleet",
    "Travel": "Travel",
    "Private Housing": "Private",
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------
def load_combined_df() -> pd.DataFrame:
    """Load the L2 pattern-analysis feather.

    The 5-minute time-bin columns only hold the values 0, 1, or 2, so we
    downcast them to int8 right after loading. For ~288 columns this cuts the
    memory footprint of the dominant block of the dataframe by ~8x relative to
    float64.
    """
    fname = f"L2_pattern_analysis_df_{INPUT_TIMEFRAME}_{INPUT_DATE}.feather"
    path = INPUT_DIR / fname
    print(f"reading {path}")
    df = pd.read_feather(path)
    time_cols = [c for c in df.columns if c not in NON_TIME_COLUMNS]
    df[time_cols] = df[time_cols].astype("int8")
    return df


def load_venue_map() -> pd.DataFrame:
    path = VENUE_MAP_DIR / "L2_station_id_and_venues.feather"
    return pd.read_feather(path)


def attach_venues(df: pd.DataFrame, venue_map: pd.DataFrame) -> pd.DataFrame:
    """Left-join the venue label onto each row and drop rows with no venue."""
    merged = df.merge(venue_map, on="station_id", how="left")
    # drop rows for stations that don't have a known venue label
    before = len(merged)
    merged = merged[merged["venue"].notnull()]
    print(f"  dropped {before - len(merged)} rows with no venue label")
    # drop rows with null start_date (defensive; shouldn't happen)
    before = len(merged)
    merged = merged[merged["start_date"].notnull()]
    if before != len(merged):
        print(f"  dropped {before - len(merged)} rows with null start_date")
    return merged


def assert_no_all_zero_time_rows(df: pd.DataFrame, time_columns: list, context: str) -> None:
    """Raise if any row in ``df`` has all-zero 5-minute time bins.

    All-zero rows are supposed to be eliminated upstream in
    step_2_daily_profile_creation/step_2_create_pattern_analysis_df.py
    (the floor/ceil binning in mark_session
    plus the all-zero backup guard ensure every emitted row has at least
    one marked bin). If any are still present here something has regressed
    upstream, so we error out loudly rather than silently dropping them.
    """
    nonzero_mask = df[time_columns].to_numpy(copy=False).any(axis=1)
    n_all_zero = int((~nonzero_mask).sum())
    if n_all_zero:
        raise ValueError(
            f"{context}: found {n_all_zero} all-zero time-bin row(s); these "
            "should have been filtered out by step_2_create_pattern_analysis_df.py."
        )


def write_outputs(
    df: pd.DataFrame,
    out_dir: pathlib.Path,
    name_stem: str,
    time_columns: list,
    write_matlab_csv: bool = True,
) -> None:
    """Write the cleaned feather (with metadata) and, if write_matlab_csv, the
    matlab-ready CSV (time bins only, no header, no index) to ``out_dir`` using
    ``name_stem`` as the base file name."""
    feather_path = out_dir / f"{name_stem}_cleaned.feather"
    csv_path = out_dir / f"{name_stem}_cleaned.csv"

    # reset index before writing feather (feather requires default RangeIndex)
    df.reset_index(drop=True).to_feather(feather_path)
    if not write_matlab_csv:
        print(f"  wrote {feather_path.name} ({len(df)} rows)")
        return
    # np.savetxt streams the numeric matrix straight to disk without building
    # a full string buffer like DataFrame.to_csv does. %d is safe because the
    # time bins are int8 (values 0, 1, or 2).
    np.savetxt(csv_path, df[time_columns].to_numpy(copy=False), fmt="%d", delimiter=",")
    print(f"  wrote {feather_path.name} and {csv_path.name} ({len(df)} rows)")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def process_l2() -> None:
    df = load_combined_df()
    venue_map = load_venue_map()

    time_columns = [c for c in df.columns if c not in NON_TIME_COLUMNS and c != "venue"]

    # overall (not split by venue)
    assert_no_all_zero_time_rows(df, time_columns, "L2 overall")
    print(f"L2 overall: {len(df)} rows")
    if len(df) > 0:
        write_outputs(df, OVERALL_OUTPUT_DIR, "L2", time_columns, write_matlab_csv=False)

    # per-venue split
    df = attach_venues(df, venue_map)

    for venue_long, venue_short in VENUE_NAME_MAP.items():
        venue_df = df[df["venue"] == venue_long].drop(columns="venue")
        assert_no_all_zero_time_rows(
            venue_df, time_columns, f"L2 {venue_short}"
        )
        print(f"L2 {venue_short}: {len(venue_df)} rows")
        if len(venue_df) == 0:
            continue
        write_outputs(venue_df, VENUE_OUTPUT_DIR, f"L2_{venue_short}", time_columns)

    del df, venue_map
    gc.collect()


if __name__ == "__main__":
    process_l2()

# %%

"""
Author: Robin Steuteville
Contact: Robin.Steuteville@nlr.gov
Date: November 2026

Take data created in step_2_create_daily_profiles, clean it, break it out by venue
and other variables as needed, and save it in a way that can be read into matlab
for analysis.

This script combines what used to be three separate scripts in the prior workflow:
    - separate_dfs_by_venue.py: merge per-station venue labels and split by venue
    - clean_data.py: previously dropped rows whose time bins are all zeros; that
      filtering now happens upstream in step_2_create_daily_profiles, so this
      script instead asserts no all-zero rows are present and errors out if any
      are found
    - convert_dfs_to_csv.py: write the time-bin matrix as a header/index-less CSV
      for MATLAB

The step_2_create_daily_profiles workflow produces a single combined feather file
per charge level (L2 and DC), so there is no need to stitch together smaller
per-date / per-venue feather files first.
"""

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
REPO_ROOT = SCRIPT_DIR.parents[3]

# Toggles for which charge levels to process. Set to False to skip the
# corresponding level entirely (no overall, venue, or power-level outputs).
include_L2 = False
include_DC = True

# Toggles for which downstream slices to build. The overall (not split) outputs
# are always written. Set these to False to skip the corresponding cleaning
# and file creation steps.
create_venue_files = False
create_dc_power_level_files = True

# Year range (inclusive) for the DC-only "recent years" subset. The overall DC
# df is filtered to start_dates whose year is in
# [DC_analysis_start_year, DC_analysis_end_year], and that subset feeds the
# DC power-level split.
DC_analysis_start_year = 2020
DC_analysis_end_year = 2023

# Date stamp on the combined pattern-analysis dfs produced by
# step_2_daily_profile_creation/new_may_2026_workflow/step_2_create_daily_profiles
INPUT_DATE = "06_02_2026"
INPUT_TIMEFRAME = "2019_through_2023"  # part of the input file name

INPUT_DIR = (
    REPO_ROOT
    / "pattern_analysis"
    / "step_2_daily_profile_creation"
    / "new_may_2026_workflow"
    / "step_2_create_daily_profiles"
    / "output_pattern_analysis_df"
    / INPUT_DATE
)

# Venue mapping feather files (station_id -> venue)
VENUE_MAP_DATE = "06_01_2026"
VENUE_MAP_DIR = SCRIPT_DIR / "step_1_list_of_stations_and_venues" / VENUE_MAP_DATE

# Power-level mapping feather files (station_id -> power_kw). Produced by
# step_2_list_of_stations_and_power_levels/create_list_of_power_levels_and_stations.py
POWER_MAP_DATE = "06_01_2026"
POWER_MAP_DIR = (
    SCRIPT_DIR / "step_2_list_of_stations_and_power_levels" / POWER_MAP_DATE
)

# Output directories. We split outputs into three sibling subdirs under the
# script directory:
#   venue_data/<today>/        per-venue cleaned dfs + matlab-ready csvs
#   overall_data/<today>/      overall (not split) cleaned dfs + csvs
#   power_level_data/<today>/  per-power-level DC cleaned dfs + csvs (2022-2023)
# Each is stamped with today's date so reruns don't overwrite prior output.
OUTPUT_DATE = dt.datetime.today().strftime("%m_%d_%Y")
OVERALL_OUTPUT_DIR = SCRIPT_DIR / "overall_data" / OUTPUT_DATE
OVERALL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
if create_venue_files:
    VENUE_OUTPUT_DIR = SCRIPT_DIR / "venue_data" / OUTPUT_DATE
    VENUE_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
if include_DC and create_dc_power_level_files:
    POWER_LEVEL_OUTPUT_DIR = SCRIPT_DIR / "power_level_data" / OUTPUT_DATE
    POWER_LEVEL_OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# DC power-level bins (kW). Stations below 20 kW are dropped. Bins are
# [20, 50), [50, 100), [100, 250), [250, inf). The short labels are used in
# the output file names (and downstream in MATLAB).
DC_POWER_BINS = [20.0, 50.0, 100.0, 250.0, float("inf")]
DC_POWER_LABELS = ["20_50", "50_100", "100_250", "250_plus"]

# Columns in the input dfs that are NOT 5-minute time bins. port_no is
# emitted by step_2_create_daily_profiles alongside the time bins; it must
# be listed here or it leaks into time_columns and (a) makes the all-zero
# row filter a no-op (port_no is always >= 1) and (b) gets written as an
# extra trailing column in the matlab CSV.
NON_TIME_COLUMNS = ["station_id", "start_date", "first_time", "last_time", "port_no"]

# Venue labels as they appear in the station/venue feather files, mapped to the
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
def load_combined_df(level: str) -> pd.DataFrame:
    """Load the single combined pattern-analysis feather for a charge level.

    The 5-minute time-bin columns only hold the values 0, 1, or 2, so we
    downcast them to int8 right after loading. For ~288 columns this cuts the
    memory footprint of the dominant block of the dataframe by ~8x relative to
    float64.
    """
    fname = f"{level}_pattern_analysis_df_{INPUT_TIMEFRAME}_{INPUT_DATE}.feather"
    path = INPUT_DIR / fname
    print(f"reading {path}")
    df = pd.read_feather(path)
    time_cols = [c for c in df.columns if c not in NON_TIME_COLUMNS]
    df[time_cols] = df[time_cols].astype("int8")
    return df


def load_venue_map(level: str) -> pd.DataFrame:
    path = VENUE_MAP_DIR / f"{level}_station_id_and_venues.feather"
    return pd.read_feather(path)


def load_power_map(level: str) -> pd.DataFrame:
    """Load the per-station rated power table (station_id -> power_kw) for a
    charge level. Produced by step_2_list_of_stations_and_power_levels."""
    path = POWER_MAP_DIR / f"{level}_station_id_and_power_levels.feather"
    return pd.read_feather(path)


def attach_venues(df: pd.DataFrame, venue_map: pd.DataFrame) -> pd.DataFrame:
    """Left-join the venue label onto each row and drop rows with no venue."""
    merged = df.merge(venue_map, on="station_id", how="left")
    # drop rows for stations that don't have a known venue label
    before = len(merged)
    merged = merged[merged["venue"].notnull()]
    print(f"  dropped {before - len(merged)} rows with no venue label")
    # drop rows with null start_date (defensive; shouldn't happen with the new
    # combined dfs but matches the prior separate_dfs_by_venue.py behavior)
    before = len(merged)
    merged = merged[merged["start_date"].notnull()]
    if before != len(merged):
        print(f"  dropped {before - len(merged)} rows with null start_date")
    return merged


def assert_no_all_zero_time_rows(df: pd.DataFrame, time_columns: list, context: str) -> None:
    """Raise if any row in ``df`` has all-zero 5-minute time bins.

    All-zero rows are supposed to be eliminated upstream in
    step_2_create_daily_profiles (the floor/ceil binning in mark_session
    plus the all-zero backup guard ensure every emitted row has at least
    one marked bin). If any are still present here something has regressed
    upstream, so we error out loudly rather than silently dropping them.
    """
    nonzero_mask = df[time_columns].to_numpy(copy=False).any(axis=1)
    n_all_zero = int((~nonzero_mask).sum())
    if n_all_zero:
        raise ValueError(
            f"{context}: found {n_all_zero} all-zero time-bin row(s); these "
            "should have been filtered out by step_2_create_daily_profiles."
        )


def write_outputs(
    df: pd.DataFrame,
    out_dir: pathlib.Path,
    name_stem: str,
    time_columns: list,
) -> None:
    """Write the cleaned feather (with metadata) and the matlab-ready CSV
    (time bins only, no header, no index) to ``out_dir`` using ``name_stem``
    as the base file name."""
    feather_path = out_dir / f"{name_stem}_cleaned.feather"
    csv_path = out_dir / f"{name_stem}_cleaned.csv"

    # reset index before writing feather (feather requires default RangeIndex)
    df.reset_index(drop=True).to_feather(feather_path)
    # np.savetxt streams the numeric matrix straight to disk without building
    # a full string buffer like DataFrame.to_csv does. %d is safe because the
    # time bins are int8 (values 0, 1, or 2).
    np.savetxt(csv_path, df[time_columns].to_numpy(copy=False), fmt="%d", delimiter=",")
    print(f"  wrote {feather_path.name} and {csv_path.name} ({len(df)} rows)")


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def process_dc_power_levels(
    dc_subset: pd.DataFrame, time_columns: list, year_label: str
) -> None:
    """Split the DC pattern-analysis df (already filtered to the configured
    analysis year range) by rated power level and write a cleaned feather +
    matlab-ready CSV per bin.

    Stations whose station_id isn't in the DC power-level map, or whose
    power_kw is below 20, are dropped. Bins are defined by ``DC_POWER_BINS``
    and ``DC_POWER_LABELS``. ``year_label`` is embedded in log messages and
    output file names (e.g. "2022_2023").
    """
    power_map = load_power_map("DC")
    # the power map now has one row per (station_id, year) so we have to merge
    # on both keys -- this lets a station that was upgraded between years use
    # its new rating for the new year rather than getting dropped as ambiguous.
    dc_subset = dc_subset.copy()
    dc_subset["year"] = pd.to_datetime(dc_subset["start_date"]).dt.year
    # the power map's year column may be float (NaN-aware); normalize both
    # sides to plain int so the merge keys line up.
    power_map = power_map.copy()
    power_map["year"] = power_map["year"].astype(int)
    dc_subset["year"] = dc_subset["year"].astype(int)
    merged = dc_subset.merge(power_map, on=["station_id", "year"], how="left")

    before = len(merged)
    merged = merged[merged["power_kw"].notnull()]
    print(
        f"DC {year_label} power split: dropped {before - len(merged)} rows with "
        f"no power_kw match for that (station_id, year)"
    )
    before = len(merged)
    merged = merged[merged["power_kw"] >= DC_POWER_BINS[0]]
    print(
        f"DC {year_label} power split: dropped {before - len(merged)} rows with "
        f"power_kw < {DC_POWER_BINS[0]} kW"
    )

    # pd.cut with right=False -> [lo, hi) intervals; the last bin extends to
    # +inf so anything >= 250 kW lands in the "250_plus" bucket.
    merged["power_bin"] = pd.cut(
        merged["power_kw"],
        bins=DC_POWER_BINS,
        labels=DC_POWER_LABELS,
        right=False,
        include_lowest=True,
    )

    for label in DC_POWER_LABELS:
        bin_df = merged[merged["power_bin"] == label].drop(
            columns=["power_kw", "power_bin", "year"]
        )
        print(f"DC {year_label} {label}: {len(bin_df)} rows")
        if len(bin_df) == 0:
            continue
        write_outputs(
            bin_df,
            POWER_LEVEL_OUTPUT_DIR,
            f"DC_{year_label}_{label}",
            time_columns,
        )


def process_level(level: str) -> None:
    print(f"\n=== processing {level} ===")
    df = load_combined_df(level)
    venue_map = load_venue_map(level) if create_venue_files else None

    time_columns = [c for c in df.columns if c not in NON_TIME_COLUMNS and c != "venue"]

    # overall (not split by venue): just drop all-zero days and save. for L2
    # the overall outputs are only consumed by the venue split, so skip it
    # entirely when venues aren't being built. for DC the overall df is also
    # needed to build the 2022-2023 subset (which feeds the power-level
    # split), so we still build it there.
    skip_l2_overall = level == "L2" and not create_venue_files
    if skip_l2_overall:
        overall_df = None
    else:
        assert_no_all_zero_time_rows(df, time_columns, f"{level} overall")
        overall_df = df
        print(f"{level} overall: {len(overall_df)} rows")
        if len(overall_df) > 0:
            write_outputs(overall_df, OVERALL_OUTPUT_DIR, level, time_columns)

    # DC-only subset: sessions in [DC_analysis_start_year, DC_analysis_end_year]
    # only (for an overall DC pattern analysis run that focuses on a specific
    # window of years)
    if level == "DC":
        analysis_years = list(
            range(DC_analysis_start_year, DC_analysis_end_year + 1)
        )
        year_label = (
            f"{DC_analysis_start_year}_{DC_analysis_end_year}"
            if DC_analysis_start_year != DC_analysis_end_year
            else f"{DC_analysis_start_year}"
        )
        start_dates = pd.to_datetime(overall_df["start_date"])
        dc_subset = overall_df.loc[start_dates.dt.year.isin(analysis_years)].copy()
        print(
            f"{level} {year_label}: {len(overall_df)} rows -> {len(dc_subset)} rows "
            f"after filtering to years {analysis_years}"
        )
        if len(dc_subset) > 0:
            feather_path = OVERALL_OUTPUT_DIR / f"DC_cleaned_{year_label}.feather"
            csv_path = OVERALL_OUTPUT_DIR / f"DC_cleaned_{year_label}.csv"
            dc_subset.reset_index(drop=True).to_feather(feather_path)
            np.savetxt(
                csv_path,
                dc_subset[time_columns].to_numpy(copy=False),
                fmt="%d",
                delimiter=",",
            )
            print(
                f"  wrote {feather_path.name} and {csv_path.name} "
                f"({len(dc_subset)} rows)"
            )

            # per-power-level split of the year-filtered DC data. stations
            # with no power_kw match in the power-level map (or with
            # power_kw < 20) are dropped.
            if create_dc_power_level_files:
                process_dc_power_levels(dc_subset, time_columns, year_label)
        del dc_subset
    del overall_df

    # per-venue split
    if not create_venue_files:
        del df
        gc.collect()
        return

    df = attach_venues(df, venue_map)

    for venue_long, venue_short in VENUE_NAME_MAP.items():
        venue_df = df[df["venue"] == venue_long].drop(columns="venue")
        assert_no_all_zero_time_rows(
            venue_df, time_columns, f"{level} {venue_short}"
        )
        print(f"{level} {venue_short}: {len(venue_df)} rows")
        if len(venue_df) == 0:
            continue
        write_outputs(venue_df, VENUE_OUTPUT_DIR, f"{level}_{venue_short}", time_columns)

    # release the per-level dataframes before the next level loads so we don't
    # hold L2 in memory while DC is being processed
    del df, venue_map
    gc.collect()


if __name__ == "__main__":
    levels_to_process = []
    if include_L2:
        levels_to_process.append("L2")
    if include_DC:
        levels_to_process.append("DC")
    if not levels_to_process:
        print("Both include_L2 and include_DC are False; nothing to do.")
    for level in levels_to_process:
        process_level(level)

# %%


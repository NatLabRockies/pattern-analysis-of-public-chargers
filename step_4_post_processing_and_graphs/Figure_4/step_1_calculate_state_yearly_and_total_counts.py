# Script that reads in the overall L2 profile dataframe produced by
# step_3_pattern_analysis_using_matlab/step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py
# (under overall_data/<profile_data_date>), merges in the per-station state
# information from the cleaned session dfs, and generates yearly and state-wise
# counts (profile counts and unique station-ID counts) for the L2 data used in
# the paper.
#
# Only the results actually used in the paper are written:
#     - years 2019-2024 only
#     - stations whose venue type is known and is not "Private Housing"
#
# Output csvs are written to data/<profile_data_date>/ and are read by
# step_2_plot_charging_profiles_by_state.py and
# ../Figure_3/bar_chart_profiles_by_year.R.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
from pathlib import Path

import pandas as pd

# ---------------------------------------------------------------------------
# configuration: pull profile_data_date from the shared
# ../current_results_variables.txt file used by every script in
# step_4_post_processing_and_graphs/
# ---------------------------------------------------------------------------
SCRIPT_DIR = Path(__file__).resolve().parent

_current_results_path = (
    SCRIPT_DIR / ".." / "current_results_variables.txt"
).resolve()
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
profile_data_date = _current_results["profile_data_date"]

REPO_ROOT = SCRIPT_DIR.parents[1]

STEP_3_PREP_DIR = (
    REPO_ROOT
    / "step_3_pattern_analysis_using_matlab"
    / "step_1_prep_profile_data_for_matlab_pattern_analysis"
)
OVERALL_DATA_DIR = STEP_3_PREP_DIR / "overall_data" / profile_data_date
VENUES_DATA_DIR = (
    STEP_3_PREP_DIR / "step_1_list_of_stations_and_venues" / profile_data_date
)

# Cleaned session dfs are used solely to look up the state for each station_id.
SESSION_DFS_DIR = REPO_ROOT / "cleaned_session_dfs" / "01_19_2025"
SESSION_L2_PATH = SESSION_DFS_DIR / "L2_with_2023_combined_basic_01_19_2025.feather"

OUTPUT_DIR = SCRIPT_DIR / "data" / profile_data_date
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Inclusion criteria for paper results
YEAR_MIN = 2019
YEAR_MAX = 2024
EXCLUDED_VENUES = {"Private Housing"}


def _build_station_state_lookup(session_df: pd.DataFrame) -> pd.DataFrame:
    """Return a station_id -> state lookup df, dropping ambiguous duplicates."""
    def create_updated_station_id(row) -> str:
        if row["id"].startswith("EVW"):
            return str(row["station_location_id"]) + "_" + str(row["postal_code"])
        # AFDC (and any other) ids reuse the existing station_id column
        return row["station_id"]

    df = session_df.copy()
    df["station_id"] = df.apply(create_updated_station_id, axis=1)
    lookup = df[["station_id", "state"]].drop_duplicates()
    # drop stations that map to more than one state (keep none)
    lookup = lookup.drop_duplicates(subset="station_id", keep=False)
    return lookup


def _load_profiles(level: str) -> pd.DataFrame:
    """Load the overall profile feather and add a year column."""
    profile_path = OVERALL_DATA_DIR / f"{level}_cleaned.feather"
    profiles = pd.read_feather(profile_path)
    profiles = profiles.dropna(subset=["start_date"])
    profiles["start_date"] = pd.to_datetime(profiles["start_date"], format="%Y-%m-%d")
    profiles["year"] = profiles["start_date"].dt.year
    return profiles


def _load_venue_lookup(level: str) -> pd.DataFrame:
    """Return station_ids that have a known venue and are not in EXCLUDED_VENUES."""
    venue_path = VENUES_DATA_DIR / f"{level}_station_id_and_venues.feather"
    venue_lookup = (
        pd.read_feather(venue_path)[["station_id", "venue"]]
        .dropna(subset=["venue"])
    )
    venue_lookup = venue_lookup[~venue_lookup["venue"].isin(EXCLUDED_VENUES)]
    return venue_lookup[["station_id"]].drop_duplicates()


def _merge_state(profiles: pd.DataFrame, session_path: Path) -> pd.DataFrame:
    session_df = pd.read_feather(session_path)
    station_states = _build_station_state_lookup(session_df)
    return profiles.merge(station_states, on="station_id", how="left")


def _write_counts(profiles: pd.DataFrame, merged: pd.DataFrame, level: str) -> dict:
    """
    Write per-year and per-state profile-count and unique-station-id csvs for
    `profiles` (already filtered to the paper's inclusion criteria) and return
    a summary dict.
    """
    yearly_counts = (
        profiles.groupby("year")
        .agg(count=("station_id", "size"),
             unique_stations=("station_id", "nunique"))
        .reset_index()
    )
    yearly_counts.to_csv(OUTPUT_DIR / f"{level}_yearly_counts.csv", index=False)

    with_state = merged.dropna(subset=["state"])
    state_counts = (
        with_state.groupby("state")
        .agg(count=("station_id", "size"),
             unique_stations=("station_id", "nunique"))
        .reset_index()
    )
    state_counts.to_csv(OUTPUT_DIR / f"{level}_state_counts.csv", index=False)

    total_profiles = len(profiles)
    total_unique_stations = profiles["station_id"].nunique()
    total_states = state_counts["state"].nunique()
    min_date = profiles["start_date"].min().date() if total_profiles else None
    max_date = profiles["start_date"].max().date() if total_profiles else None

    print(f"{level} states:", state_counts["state"].unique())
    print(f"{level} state count:", total_states)
    print(f"{level} total profiles:", total_profiles)
    print(f"{level} unique station_ids:", total_unique_stations)
    print(f"{level} profiles with state:", merged["state"].notna().sum())
    print(f"{level} date range: {min_date} to {max_date}")

    return {
        "level": level,
        "year_min": YEAR_MIN,
        "year_max": YEAR_MAX,
        "total_profiles": total_profiles,
        "total_unique_stations": total_unique_stations,
        "total_states": total_states,
        "min_date": min_date,
        "max_date": max_date,
    }


if __name__ == "__main__":
    L2_profiles = _load_profiles("L2")

    # Restrict to the years reported in the paper.
    L2_profiles = L2_profiles[
        (L2_profiles["year"] >= YEAR_MIN) & (L2_profiles["year"] <= YEAR_MAX)
    ]

    # Restrict to stations with a known venue type that is not Private Housing.
    L2_venue_stations = _load_venue_lookup("L2")
    L2_profiles = L2_profiles.merge(L2_venue_stations, on="station_id", how="inner")

    L2_merged = _merge_state(L2_profiles, SESSION_L2_PATH)

    L2_summary = _write_counts(L2_profiles, L2_merged, "L2")

    totals = pd.DataFrame([L2_summary])
    totals.to_csv(OUTPUT_DIR / "profile_totals.csv", index=False)

    print(f"Wrote yearly and state count csvs under {OUTPUT_DIR}/")
    print(f"Wrote profile totals to {OUTPUT_DIR / 'profile_totals.csv'}")
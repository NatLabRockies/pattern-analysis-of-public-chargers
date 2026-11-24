# script to classify each cluster (for each venue, L2 and DC) into a
# behavior type using the percentage-of-0s-per-time data produced by the
# detailed cluster plots step. Results are saved to
#   cluster_behavior_type/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<results_date>/
# and are intended to be consumed by the sunplot scripts in this folder.
#
# Behavior type definitions (using "percent active" = 100 - percent_0).
# Rules are checked in the order listed; the first match wins.
#
# L2:
#   Sparse:                 max active across all times < 40.
#   Always Connected:       min active over the full day > 50.
#   Overnight:              max active in 12am-6am >= 80, max active in 6pm-12am >= 80,
#                           min active in 10am-2pm < 40.
#   Extended Early Morning: max active in 12am-6am >= 80, max active in 6pm-12am < 50,
#                           max active after 11am >= 50.
#   Early Morning:          max active in 12am-6am >= 80, max active after 11am < 50.
#   Extended Evening:       max active in 6pm-12am >= 80, max active in 12am-6am < 50,
#                           max active before 1pm >= 50.
#   Evening:                max active in 6pm-12am >= 80, max active before 1pm < 50.
#   Morning:                max active in 6am-12pm >= 80, max active before 4am < 40,
#                           max active after 2pm < 40.
#   All Day:                min active in 10am-2pm > 50, max active in 12am-4am < 40,
#                           max active in 8pm-12am < 40.
#   Unclassified:           does not satisfy any of the above (safety net; not
#                           expected to fire under the current results).
#
# DC:
#   Low-frequency Sparse:  max active across all times < 20.
#   High-frequency Sparse: max active across all times < 40 and peak > 20.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import os
from datetime import date
from pathlib import Path

import pandas as pd
import re

## User Inputs
L2_venues = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
DC_venues = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
# random_number_seed and matlab_results_date are shared by every plotting
# script in graphs_for_paper_may_2026 -- edit them once in
# current_results_variables.txt and they will propagate everywhere.
_current_results_path = Path(__file__).resolve().parents[1] / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
random_number_seed = int(_current_results["random_number_seed"])
cluster_algorithm = _current_results["cluster_algorithm"]
matlab_results_date = _current_results["matlab_results_date"]
results_date = matlab_results_date

# constants
CLUSTER = 'Cluster'
BEHAVIOR_TYPE = 'behavior_type'
L2 = 'L2'
DC = 'DC'

# Path to the percentage_of_0s feather files produced by
# step_2_create_dfs_for_detailed_cluster_plots.py
# (relative to this script's directory).
DETAILED_CLUSTER_PLOT_DATA_ROOT = (
    "../detailed_cluster_plots/data/" + cluster_algorithm + "/by_venue"
)

# Output structure mirrors detailed_cluster_plots data structure.
OUTPUT_ROOT = str(Path(__file__).resolve().parent / "cluster_behavior_type" / cluster_algorithm / "by_venue")

# Allowed behavior types -- the sunplot scripts assume these exact strings.
L2_BEHAVIOR_TYPES = [
    "Sparse",
    "Always Connected",
    "Overnight",
    "Extended Early Morning",
    "Early Morning",
    "Extended Evening",
    "Evening",
    "Morning",
    "All Day",
]
DC_BEHAVIOR_TYPES = ["Low-frequency Sparse", "High-frequency Sparse"]


def _percent_active(percent_0_series: pd.Series) -> pd.Series:
    return 100.0 - percent_0_series


def _window_mask(time_minutes: pd.Series, start_min: float, end_min: float) -> pd.Series:
    """Mask for time values where start_min <= time < end_min (minutes since midnight)."""
    return (time_minutes >= start_min) & (time_minutes < end_min)


def classify_l2_cluster(active: pd.Series, time_minutes: pd.Series) -> str:
    """Classify a single L2 cluster into one of the L2 behavior types.

    active: percent-active values indexed in the same order as time_minutes.
    time_minutes: minutes since midnight (0..1435), 5-minute resolution.
    """
    early_morning = active[_window_mask(time_minutes, 0, 360)]      # 12am-6am
    morning = active[_window_mask(time_minutes, 360, 720)]          # 6am-12pm
    evening = active[_window_mask(time_minutes, 1080, 1440)]        # 6pm-12am
    midday = active[_window_mask(time_minutes, 600, 840)]           # 10am-2pm
    overnight_late = active[_window_mask(time_minutes, 0, 240)]     # 12am-4am
    overnight_early = active[_window_mask(time_minutes, 1200, 1440)]  # 8pm-12am
    before_4am = active[_window_mask(time_minutes, 0, 240)]
    before_1pm = active[_window_mask(time_minutes, 0, 780)]
    after_11am = active[time_minutes >= 660]
    after_2pm = active[time_minutes >= 840]

    overall_max = active.max()
    overall_min = active.min()
    peak_em = early_morning.max()
    peak_morn = morning.max()
    peak_eve = evening.max()
    min_midday = midday.min()

    # Sparse: less than 40% active at all times.
    if overall_max < 40:
        return "Sparse"

    # Always Connected: never drops below 50% active.
    if overall_min > 50:
        return "Always Connected"

    # Overnight: peaks both at the start and end of the day, with a midday dip.
    if peak_em >= 80 and peak_eve >= 80 and min_midday < 40:
        return "Overnight"

    # Extended Early Morning
    if peak_em >= 80 and peak_eve < 50 and after_11am.max() >= 50:
        return "Extended Early Morning"

    # Early Morning
    if peak_em >= 80 and after_11am.max() < 50:
        return "Early Morning"

    # Extended Evening
    if peak_eve >= 80 and peak_em < 50 and before_1pm.max() >= 50:
        return "Extended Evening"

    # Evening
    if peak_eve >= 80 and before_1pm.max() < 50:
        return "Evening"

    # Morning
    if (
        peak_morn >= 80
        and before_4am.max() < 40
        and after_2pm.max() < 40
    ):
        return "Morning"

    # All Day
    if (
        min_midday > 50
        and overnight_late.max() < 40
        and overnight_early.max() < 40
    ):
        return "All Day"

    # If a cluster does not satisfy any of the defined behavior types, mark it
    # so the caller (and the analyst) can update the L2 behavior-type
    # definitions to cover the new shape.
    return "Unclassified"


def classify_dc_cluster(active: pd.Series, time_minutes: pd.Series) -> str:
    overall_max = active.max()
    if overall_max < 20:
        return "Low-frequency Sparse"
    if overall_max < 40:
        return "High-frequency Sparse"
    # If a DC cluster does not satisfy either sparse definition, mark it so
    # the caller (and the analyst) can update DC behavior-type definitions.
    return "Unclassified"


def _extract_cluster_number(column_name: str) -> int:
    # Columns are formatted as e.g. "1 (9%)" by step_2_create_dfs_for_detailed_cluster_plots.py
    match = re.match(r"\s*(\d+)", str(column_name))
    if match is None:
        raise ValueError(f"Could not parse cluster number from column: {column_name!r}")
    return int(match.group(1))


def _percent_0_path(l2_or_dc: str, venue: str) -> Path:
    return Path(
        DETAILED_CLUSTER_PLOT_DATA_ROOT
    ) / f"{l2_or_dc}_{venue}" / f"random_{random_number_seed}" / matlab_results_date / (
        f"percentage_of_0s_by_cluster_{l2_or_dc}_{venue}.feather"
    )


def _output_dir(l2_or_dc: str, venue: str) -> Path:
    path = Path(OUTPUT_ROOT) / f"{l2_or_dc}_{venue}" / f"random_{random_number_seed}" / results_date
    path.mkdir(parents=True, exist_ok=True)
    return path


def classify_venue(l2_or_dc: str, venue: str) -> pd.DataFrame:
    percent_0_path = _percent_0_path(l2_or_dc, venue)
    if not percent_0_path.exists():
        print(f"[skip] {l2_or_dc}_{venue}: missing {percent_0_path}")
        return pd.DataFrame(columns=[CLUSTER, BEHAVIOR_TYPE])

    df = pd.read_feather(percent_0_path)
    time_minutes = df["Time"].astype(float).reset_index(drop=True)
    cluster_columns = [c for c in df.columns if c != "Time"]

    rows = []
    for col in cluster_columns:
        cluster_num = _extract_cluster_number(col)
        active = _percent_active(df[col].astype(float)).reset_index(drop=True)
        if l2_or_dc == L2:
            behavior = classify_l2_cluster(active, time_minutes)
        else:
            behavior = classify_dc_cluster(active, time_minutes)
        rows.append({CLUSTER: cluster_num, BEHAVIOR_TYPE: behavior})

    result = pd.DataFrame(rows).sort_values(CLUSTER).reset_index(drop=True)

    out_dir = _output_dir(l2_or_dc, venue)
    result.to_feather(out_dir / "cluster_behavior_types.feather")
    result.to_csv(out_dir / "cluster_behavior_types.csv", index=False)
    print(f"[ok]  {l2_or_dc}_{venue}: wrote {out_dir / 'cluster_behavior_types.feather'}")
    print(result.to_string(index=False))
    return result


def load_cluster_behavior_types(
    l2_or_dc: str,
    venue: str,
    random_number_seed_to_use: int,
    cluster_behavior_types_date: str,
    root: str = OUTPUT_ROOT,
) -> pd.DataFrame:
    """Helper for the sunplot scripts to load the saved classifications."""
    path = (
        Path(root)
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed_to_use}"
        / cluster_behavior_types_date
        / "cluster_behavior_types.feather"
    )
    if not path.exists():
        raise FileNotFoundError(
            f"Missing cluster behavior types feather {path}. Run "
            "step_3_calculate_cluster_behavior_types.py (see sunplots/README.md, step 2) "
            "before re-running this sunplot script."
        )
    return pd.read_feather(path)


if __name__ == "__main__":
    print(f"Writing cluster behavior types under {OUTPUT_ROOT}/<venue>/random_{random_number_seed}/{results_date}/")
    for venue in L2_venues:
        classify_venue(L2, venue)
    for venue in DC_venues:
        classify_venue(DC, venue)

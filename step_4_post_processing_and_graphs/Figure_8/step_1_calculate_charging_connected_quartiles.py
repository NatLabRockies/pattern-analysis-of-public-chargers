# Script to compute the mean and 25th/75th percentiles of the
# Charging / Connected-Not-Charging / Not-Occupied values used by
# step_2_create_charging_connected_bar_chart.R (Figure 8).
#
# For every (venue, behavior_type, day_type) cell shown in the bar chart, the
# mean and the 25th / 75th percentiles of the per-profile percent values are
# stored as fractions (0-1) for the bar heights and the quartile overlay.
#
# Input feathers come from:
#   ../Figure_7/sunplot_dfs/L2_<venue>/
#       random_<seed>/<matlab_results_date>/L2_<venue>_with_all_info_complete_patterns_df.feather
#
# Outputs, mirroring the per-venue layout of
# ../Figure_7/step_2_create_per_cluster_percentage_dfs.py:
#   data/L2_<venue>/random_<seed>/<matlab_results_date>/
#       L2_<venue>_charging_connected_quartiles.{feather,csv}
#   data/overall/
#       L2_overall_charging_connected_quartiles.{feather,csv}
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

# %%
from pathlib import Path

import numpy as np
import pandas as pd

# ---- User Inputs ----
# Venues to process. Keep these aligned with the R script's venue_levels.
L2_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']

# random_number_seed and matlab_results_date are shared
# by every script in step_4_post_processing_and_graphs/ -- edit them once in
# ../current_results_variables.txt and they will propagate everywhere.
_current_results_path = Path(__file__).resolve().parents[1] / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
random_number_seed = int(_current_results["random_number_seed"])
matlab_results_date = _current_results["matlab_results_date"]

# Inputs come from the per-venue feather written by
# ../Figure_7/step_5_create_sunplot.py (one row per profile, with
# behavior_type, day_type, percent_0, percent_1, percent_2 columns).
SUNPLOT_DFS_ROOT = (
    Path(__file__).resolve().parents[1]
    / "Figure_7"
    / "sunplot_dfs"
)

# Outputs nest under this script's directory in the same shape as
# ../Figure_7/data/.
OUTPUT_ROOT = Path(__file__).resolve().parent / "data"

# Status labels used by the R script's label_to_status helper.
# percent_0 -> "NO" (Not Occupied), percent_1 -> "CH" (Charging),
# percent_2 -> "CNC" (Connected Not Charging).
STATUS_LABEL = {0: "NO", 1: "CH", 2: "CNC"}


def _input_feather_path(venue: str) -> Path:
    return (
        SUNPLOT_DFS_ROOT
        / f"L2_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
        / f"L2_{venue}_with_all_info_complete_patterns_df.feather"
    )


def _output_dir(venue: str) -> Path:
    path = (
        OUTPUT_ROOT
        / f"L2_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


PERCENT_COLS = ["percent_0", "percent_1", "percent_2"]


def _summary_rows(df: pd.DataFrame, group_cols: list[str], venue: str, behavior: str | None) -> list[dict]:
    """Mean and 25th/75th percentiles per status for each group in df.

    If behavior is None the behavior label is taken from the behavior_type
    group key; otherwise the given label (e.g. "Overall") is used.
    """
    rows = []
    for keys, group in df.groupby(group_cols, sort=False):
        if not isinstance(keys, tuple):
            keys = (keys,)
        key_map = dict(zip(group_cols, keys))
        n = len(group)
        if n == 0:
            continue
        values_2d = group[PERCENT_COLS].to_numpy(dtype=np.float64)
        for col_idx, status_label in STATUS_LABEL.items():
            col_values = values_2d[:, col_idx]
            # Divided by 100 so values are fractions (0-1) matching the R
            # bar-chart's percent + grouped mode, where each bar height equals
            # mean(percent_X) / 100 (the three per-row percentages sum to 100).
            rows.append({
                "venue": venue,
                "behavior": key_map["behavior_type"] if behavior is None else behavior,
                "daytype": key_map["day_type"],
                "status": status_label,
                "n": n,
                "mean": col_values.mean() / 100.0,
                "q25": float(np.percentile(col_values, 25)) / 100.0,
                "q75": float(np.percentile(col_values, 75)) / 100.0,
            })
    return rows


def compute_quartiles(venue: str) -> pd.DataFrame | None:
    in_path = _input_feather_path(venue)
    if not in_path.exists():
        print(f"⚠️  Missing input for L2 {venue}: {in_path}. Skipping.")
        return None

    df = pd.read_feather(str(in_path))[["behavior_type", "day_type", *PERCENT_COLS]]

    rows = _summary_rows(df, ["behavior_type", "day_type"], venue, None)
    # "Overall" behavior row: all profiles for this venue regardless of
    # behavior_type (used for the Overall behavior column).
    rows += _summary_rows(df, ["day_type"], venue, "Overall")

    out_df = pd.DataFrame(rows)
    out_dir = _output_dir(venue)
    stem = f"L2_{venue}_charging_connected_quartiles"
    out_df.to_feather(str(out_dir / f"{stem}.feather"))
    out_df.to_csv(str(out_dir / f"{stem}.csv"), index=False)
    print(f"✅ Wrote quartiles for L2 {venue} ({len(out_df)} rows) -> {out_dir}")
    return out_df


def compute_cross_venue_stats(venues: list[str]) -> pd.DataFrame | None:
    """Compute per-behavior Overall-venue stats and the Overall/Overall cell.

    Pools all venues' per-profile feathers by (behavior_type, day_type) to
    produce 'venue = Overall' rows for every behavior type, plus an
    'Overall/Overall' cell (all behaviors and venues pooled).
    Output is saved to data/overall/.
    """
    dfs = []
    for venue in venues:
        in_path = _input_feather_path(venue)
        if in_path.exists():
            dfs.append(pd.read_feather(str(in_path))[["behavior_type", "day_type", *PERCENT_COLS]])

    if not dfs:
        print("\u26a0\ufe0f  No input data found for L2 cross-venue stats. Skipping.")
        return None

    combined_df = pd.concat(dfs, ignore_index=True)
    rows = _summary_rows(combined_df, ["behavior_type", "day_type"], "Overall", None)
    rows += _summary_rows(combined_df, ["day_type"], "Overall", "Overall")

    out_df = pd.DataFrame(rows)
    out_dir = OUTPUT_ROOT / "overall"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = "L2_overall_charging_connected_quartiles"
    out_df.to_feather(str(out_dir / f"{stem}.feather"))
    out_df.to_csv(str(out_dir / f"{stem}.csv"), index=False)
    print(f"\u2705 Wrote cross-venue Overall quartiles for L2 ({len(out_df)} rows) -> {out_dir}")
    return out_df


if __name__ == "__main__":
    for venue in L2_VENUES:
        compute_quartiles(venue)
    compute_cross_venue_stats(L2_VENUES)

# %%

# Script to compute bootstrap confidence intervals and 25th/75th percentiles
# for the average Charging / Connected-Not-Charging / Not-Occupied values
# used by create_charging_connected_bar_chart.R.
#
# For every (venue, behavior_type, day_type) cell shown in the bar chart:
#   - Bootstrap CIs: resample per-profile rows with replacement and recompute
#     mean(percent_0/1/2); 2.5th/97.5th percentiles across iterations form
#     the CI shown as two dots + line in the R figure.
#   - Quartiles: 25th and 75th percentiles of the raw per-profile percent
#     values, stored as fractions (0-1) for the quartile overlay plot.
#
# Input feathers come from:
#   sunplots/sunplot_dfs/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/
#       random_<seed>/<matlab_results_date>/<L2|DC>_<venue>_with_all_info_complete_patterns_df.feather
#
# Output mirrors the per-venue layout of
# Figure_7/step_2_create_dfs_for_detailed_cluster_plots.py:
#   data/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<matlab_results_date>/
#       <L2|DC>_<venue>_charging_connected_bootstrap_cis.{feather,csv}
# (the same files now also contain q25 / q75 columns)
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026
# %%
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

# ---- User Inputs ----
# Venues to process. Keep these aligned with the R script's venue_levels.
L2_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
DC_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
# Number of bootstrap resamples per (venue, behavior_type, day_type) cell.
N_BOOTSTRAP = 1000
# Two-sided percentile bounds (95% CI by default).
CI_LOW_PERCENTILE = 2.5
CI_HIGH_PERCENTILE = 97.5
# Seed used when constructing the bootstrap resampling RNG; fixed so reruns
# produce identical CIs.
BOOTSTRAP_SEED = 12345

# random_number_seed, cluster_algorithm, and matlab_results_date are shared
# by every plotting script in graphs_for_paper_may_2026 -- edit them once in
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

# Inputs come from the per-venue feather written by
# Figure_7/step_5_sunplot_matplotlib_wider_inner.py (one row per profile, with
# behavior_type, day_type, percent_0, percent_1, percent_2 columns).
SUNPLOT_DFS_ROOT = (
    Path(__file__).resolve().parents[1]
    / "sunplots"
    / "sunplot_dfs"
    / cluster_algorithm
    / "by_venue"
)

# Outputs nest under this script's directory in the same shape as the
# detailed-cluster-plots data folder.
OUTPUT_ROOT = Path(__file__).resolve().parent / "data" / cluster_algorithm / "by_venue"

# Status labels used by the R script's label_to_status helper.
# percent_0 -> "NO" (Not Occupied), percent_1 -> "CH" (Charging),
# percent_2 -> "CNC" (Connected Not Charging).
STATUS_LABEL = {0: "NO", 1: "CH", 2: "CNC"}


def _input_feather_path(l2_or_dc: str, venue: str) -> Path:
    return (
        SUNPLOT_DFS_ROOT
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
        / f"{l2_or_dc}_{venue}_with_all_info_complete_patterns_df.feather"
    )


def _output_dir(l2_or_dc: str, venue: str) -> Path:
    path = (
        OUTPUT_ROOT
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


def compute_bootstrap_cis(l2_or_dc: str, venue: str) -> pd.DataFrame | None:
    in_path = _input_feather_path(l2_or_dc, venue)
    if not in_path.exists():
        print(f"⚠️  Missing input for {l2_or_dc} {venue}: {in_path}. Skipping.")
        return None

    df = pd.read_feather(str(in_path))[
        ["behavior_type", "day_type", "percent_0", "percent_1", "percent_2"]
    ]

    # Single RNG for this venue; reseeded per call so the CIs for any one
    # venue are independent of the order venues are processed in.
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    rows = []
    for (behavior, daytype), group in df.groupby(["behavior_type", "day_type"], sort=False):
        n = len(group)
        if n == 0:
            continue
        values_2d = group[["percent_0", "percent_1", "percent_2"]].to_numpy(dtype=np.float64)
        for col_idx, status_label in STATUS_LABEL.items():
            col_values = values_2d[:, col_idx]
            # scipy.stats.bootstrap draws n_resamples resamples and returns the
            # CI directly. confidence_level is derived from the two percentile
            # bounds so it works for any symmetric or asymmetric bounds.
            result = stats.bootstrap(
                (col_values,),
                statistic=np.mean,
                n_resamples=N_BOOTSTRAP,
                confidence_level=(CI_HIGH_PERCENTILE - CI_LOW_PERCENTILE) / 100,
                random_state=rng,
                method="percentile",
            )
            # Stored as fractions (0-1) so they match the R bar-chart's
            # percent + grouped mode, where each bar height equals
            # mean(percent_X) / sum_X mean(percent_X) = mean(percent_X) / 100
            # (the three per-row percentages always sum to 100).
            rows.append({
                "venue": venue,
                "l2_or_dc": l2_or_dc,
                "behavior": behavior,
                "daytype": daytype,
                "status": status_label,
                "n": n,
                "mean": col_values.mean() / 100.0,
                "ci_lower": result.confidence_interval.low / 100.0,
                "ci_upper": result.confidence_interval.high / 100.0,
                # Raw per-profile percentiles (not of bootstrap means).  Divided
                # by 100 so they are on the same 0-1 scale as the bar heights.
                "q25": float(np.percentile(col_values, 25)) / 100.0,
                "q75": float(np.percentile(col_values, 75)) / 100.0,
            })

    # Also compute an "Overall" behavior row by pooling all profiles for this
    # venue regardless of behavior_type (used for the Overall behavior column).
    for daytype_val, daytype_group in df.groupby("day_type", sort=False):
        n_overall = len(daytype_group)
        if n_overall == 0:
            continue
        values_2d_overall = daytype_group[
            ["percent_0", "percent_1", "percent_2"]
        ].to_numpy(dtype=np.float64)
        for col_idx, status_label in STATUS_LABEL.items():
            col_values = values_2d_overall[:, col_idx]
            result = stats.bootstrap(
                (col_values,),
                statistic=np.mean,
                n_resamples=N_BOOTSTRAP,
                confidence_level=(CI_HIGH_PERCENTILE - CI_LOW_PERCENTILE) / 100,
                random_state=rng,
                method="percentile",
            )
            rows.append({
                "venue": venue,
                "l2_or_dc": l2_or_dc,
                "behavior": "Overall",
                "daytype": daytype_val,
                "status": status_label,
                "n": n_overall,
                "mean": col_values.mean() / 100.0,
                "ci_lower": result.confidence_interval.low / 100.0,
                "ci_upper": result.confidence_interval.high / 100.0,
                "q25": float(np.percentile(col_values, 25)) / 100.0,
                "q75": float(np.percentile(col_values, 75)) / 100.0,
            })

    out_df = pd.DataFrame(rows)
    out_dir = _output_dir(l2_or_dc, venue)
    out_df.to_feather(str(out_dir / f"{l2_or_dc}_{venue}_charging_connected_bootstrap_cis.feather"))
    out_df.to_csv(
        str(out_dir / f"{l2_or_dc}_{venue}_charging_connected_bootstrap_cis.csv"),
        index=False,
    )
    print(f"✅ Wrote bootstrap CIs for {l2_or_dc} {venue} ({len(out_df)} rows) -> {out_dir}")
    return out_df


def compute_cross_venue_stats(l2_or_dc: str, venues: list[str]) -> pd.DataFrame | None:
    """Compute per-behavior Overall-venue stats and the Overall/Overall cell.

    Pools all venues' per-profile feathers by (behavior_type, day_type) to
    produce 'venue = Overall' rows for every behavior type, plus an
    'Overall/Overall' cell (all behaviors and venues pooled).
    Output is saved to data/<cluster_algorithm>/overall/.
    """
    dfs = []
    for venue in venues:
        in_path = _input_feather_path(l2_or_dc, venue)
        if in_path.exists():
            venue_df = pd.read_feather(str(in_path))[
                ["behavior_type", "day_type", "percent_0", "percent_1", "percent_2"]
            ]
            dfs.append(venue_df)

    if not dfs:
        print(f"\u26a0\ufe0f  No input data found for {l2_or_dc} cross-venue stats. Skipping.")
        return None

    combined_df = pd.concat(dfs, ignore_index=True)
    rng = np.random.default_rng(BOOTSTRAP_SEED)
    rows = []

    # Per-behavior rows: pool all venues' profiles for each (behavior_type, day_type)
    for (behavior, daytype), group in combined_df.groupby(
        ["behavior_type", "day_type"], sort=False
    ):
        n = len(group)
        if n == 0:
            continue
        values_2d = group[
            ["percent_0", "percent_1", "percent_2"]
        ].to_numpy(dtype=np.float64)
        for col_idx, status_label in STATUS_LABEL.items():
            col_values = values_2d[:, col_idx]
            result = stats.bootstrap(
                (col_values,),
                statistic=np.mean,
                n_resamples=N_BOOTSTRAP,
                confidence_level=(CI_HIGH_PERCENTILE - CI_LOW_PERCENTILE) / 100,
                random_state=rng,
                method="percentile",
            )
            rows.append({
                "venue": "Overall",
                "l2_or_dc": l2_or_dc,
                "behavior": behavior,
                "daytype": daytype,
                "status": status_label,
                "n": n,
                "mean": col_values.mean() / 100.0,
                "ci_lower": result.confidence_interval.low / 100.0,
                "ci_upper": result.confidence_interval.high / 100.0,
                "q25": float(np.percentile(col_values, 25)) / 100.0,
                "q75": float(np.percentile(col_values, 75)) / 100.0,
            })

    # Overall/Overall rows: pool across all venues and all behavior types
    for daytype_val, daytype_group in combined_df.groupby("day_type", sort=False):
        n = len(daytype_group)
        if n == 0:
            continue
        values_2d = daytype_group[
            ["percent_0", "percent_1", "percent_2"]
        ].to_numpy(dtype=np.float64)
        for col_idx, status_label in STATUS_LABEL.items():
            col_values = values_2d[:, col_idx]
            result = stats.bootstrap(
                (col_values,),
                statistic=np.mean,
                n_resamples=N_BOOTSTRAP,
                confidence_level=(CI_HIGH_PERCENTILE - CI_LOW_PERCENTILE) / 100,
                random_state=rng,
                method="percentile",
            )
            rows.append({
                "venue": "Overall",
                "l2_or_dc": l2_or_dc,
                "behavior": "Overall",
                "daytype": daytype_val,
                "status": status_label,
                "n": n,
                "mean": col_values.mean() / 100.0,
                "ci_lower": result.confidence_interval.low / 100.0,
                "ci_upper": result.confidence_interval.high / 100.0,
                "q25": float(np.percentile(col_values, 25)) / 100.0,
                "q75": float(np.percentile(col_values, 75)) / 100.0,
            })

    out_df = pd.DataFrame(rows)
    out_dir = OUTPUT_ROOT.parent / "overall"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{l2_or_dc}_overall_charging_connected_bootstrap_cis"
    out_df.to_feather(str(out_dir / f"{stem}.feather"))
    out_df.to_csv(str(out_dir / f"{stem}.csv"), index=False)
    print(f"\u2705 Wrote cross-venue Overall bootstrap CIs for {l2_or_dc} ({len(out_df)} rows) -> {out_dir}")
    return out_df


if __name__ == "__main__":
    for venue in L2_VENUES:
        compute_bootstrap_cis("L2", venue)
    compute_cross_venue_stats("L2", L2_VENUES)
    for venue in DC_VENUES:
        compute_bootstrap_cis("DC", venue)
    compute_cross_venue_stats("DC", DC_VENUES)

# %%

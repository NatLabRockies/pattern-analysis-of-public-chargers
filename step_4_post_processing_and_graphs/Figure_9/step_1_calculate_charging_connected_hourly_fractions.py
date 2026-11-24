# Script to compute the fraction of profiles in Charging / Connected-Not-Charging /
# Not-Occupied states at each 5-minute interval across the 24-hour day.
#
# For every (venue, behavior_type, day_type) cell, for each of the 288 5-minute
# time bins ("0.0", "5.0", ..., "1435.0"):
#   frac = mean(profiles in state X at time t)
#
# Input feathers (same as calculate_charging_connected_bootstrap_cis_and_quartiles.py):
#   sunplots/sunplot_dfs/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/
#       random_<seed>/<matlab_results_date>/<L2|DC>_<venue>_with_all_info_complete_patterns_df.feather
#
# Outputs:
#   data/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<matlab_results_date>/
#       <L2|DC>_<venue>_charging_connected_hourly_fractions.{feather,csv}
#   data/<cluster_algorithm>/overall/
#       <L2|DC>_overall_charging_connected_hourly_fractions.{feather,csv}
#
# Columns: venue, l2_or_dc, behavior, daytype, time_minutes, status, n, frac
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026
# %%
from pathlib import Path

import numpy as np
import pandas as pd

# ---- User Inputs ----
L2_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
DC_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']

# Status labels: 0 = Not Occupied, 1 = Charging, 2 = Connected Not Charging
STATUS_LABEL = {0: "NO", 1: "CH", 2: "CNC"}

_current_results_path = Path(__file__).resolve().parents[1] / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
random_number_seed = int(_current_results["random_number_seed"])
cluster_algorithm = _current_results["cluster_algorithm"]
matlab_results_date = _current_results["matlab_results_date"]

SUNPLOT_DFS_ROOT = (
    Path(__file__).resolve().parents[1]
    / "sunplots"
    / "sunplot_dfs"
    / cluster_algorithm
    / "by_venue"
)
OUTPUT_ROOT = Path(__file__).resolve().parent / "data" / cluster_algorithm / "by_venue"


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


def _is_time_col(col_name: str) -> bool:
    try:
        float(col_name)
        return True
    except (ValueError, TypeError):
        return False


def _get_time_cols(df: pd.DataFrame) -> list[str]:
    return sorted(
        [c for c in df.columns if _is_time_col(c)],
        key=lambda x: float(x),
    )


def _compute_fractions(arr: np.ndarray, time_minutes: list[int], venue: str,
                       l2_or_dc: str, behavior: str, daytype: str) -> list[dict]:
    """arr: (N, T) int8 array with values 0/1/2. Returns one row per (status, time_minutes)."""
    N, T = arr.shape
    if N == 0:
        return []

    rows = []
    for state, label in STATUS_LABEL.items():
        p = (arr == state).mean(axis=0).astype(np.float64)  # (T,)
        for t_idx, t_min in enumerate(time_minutes):
            rows.append({
                "venue": venue,
                "l2_or_dc": l2_or_dc,
                "behavior": behavior,
                "daytype": daytype,
                "time_minutes": t_min,
                "status": label,
                "n": N,
                "frac": float(p[t_idx]),
            })
    return rows


def compute_hourly_fractions(l2_or_dc: str, venue: str) -> pd.DataFrame | None:
    in_path = _input_feather_path(l2_or_dc, venue)
    if not in_path.exists():
        print(f"⚠️  Missing input for {l2_or_dc} {venue}: {in_path}. Skipping.")
        return None

    df = pd.read_feather(str(in_path))
    time_cols = _get_time_cols(df)
    time_minutes = [int(float(c)) for c in time_cols]

    rows = []
    for (behavior, daytype), group in df.groupby(["behavior_type", "day_type"], sort=False):
        arr = group[time_cols].to_numpy(dtype=np.int8)
        rows.extend(_compute_fractions(arr, time_minutes, venue, l2_or_dc, behavior, daytype))

    # "Overall" behavior: pool all behavior types per daytype
    for daytype, daytype_group in df.groupby("day_type", sort=False):
        arr = daytype_group[time_cols].to_numpy(dtype=np.int8)
        rows.extend(_compute_fractions(arr, time_minutes, venue, l2_or_dc, "Overall", daytype))

    out_df = pd.DataFrame(rows)
    out_dir = _output_dir(l2_or_dc, venue)
    stem = f"{l2_or_dc}_{venue}_charging_connected_hourly_fractions"
    out_df.to_feather(str(out_dir / f"{stem}.feather"))
    out_df.to_csv(str(out_dir / f"{stem}.csv"), index=False)
    print(f"✅ Wrote hourly fractions for {l2_or_dc} {venue} ({len(out_df)} rows) -> {out_dir}")
    return out_df


def compute_cross_venue_fractions(l2_or_dc: str, venues: list[str]) -> pd.DataFrame | None:
    """Pool all venues' per-profile feathers to produce venue='Overall' rows."""
    dfs = []
    for venue in venues:
        in_path = _input_feather_path(l2_or_dc, venue)
        if in_path.exists():
            dfs.append(pd.read_feather(str(in_path)))

    if not dfs:
        print(f"⚠️  No input data found for {l2_or_dc} cross-venue fractions. Skipping.")
        return None

    combined_df = pd.concat(dfs, ignore_index=True)
    time_cols = _get_time_cols(combined_df)
    time_minutes = [int(float(c)) for c in time_cols]

    rows = []
    for (behavior, daytype), group in combined_df.groupby(["behavior_type", "day_type"], sort=False):
        arr = group[time_cols].to_numpy(dtype=np.int8)
        rows.extend(_compute_fractions(arr, time_minutes, "Overall", l2_or_dc, behavior, daytype))

    for daytype, daytype_group in combined_df.groupby("day_type", sort=False):
        arr = daytype_group[time_cols].to_numpy(dtype=np.int8)
        rows.extend(_compute_fractions(arr, time_minutes, "Overall", l2_or_dc, "Overall", daytype))

    out_df = pd.DataFrame(rows)
    out_dir = OUTPUT_ROOT.parent / "overall"
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = f"{l2_or_dc}_overall_charging_connected_hourly_fractions"
    out_df.to_feather(str(out_dir / f"{stem}.feather"))
    out_df.to_csv(str(out_dir / f"{stem}.csv"), index=False)
    print(f"✅ Wrote cross-venue hourly fractions for {l2_or_dc} ({len(out_df)} rows) -> {out_dir}")
    return out_df


if __name__ == "__main__":
    for venue in L2_VENUES:
        compute_hourly_fractions("L2", venue)
    compute_cross_venue_fractions("L2", L2_VENUES)
    for venue in DC_VENUES:
        compute_hourly_fractions("DC", venue)
    compute_cross_venue_fractions("DC", DC_VENUES)

# %%

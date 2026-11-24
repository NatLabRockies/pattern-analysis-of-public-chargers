# Script to reshape per-station-day occupancy percentages into box-plot
# summary statistics consumed by charging_connected_time_box_plots_by_venue.R.
#
# For every venue we read the sunplot per-venue feather (one row per
# station-day, with percent_0/1/2 columns), convert the three percentages to
# hours per day (multiply by 24/100), and compute the 5-number summary +
# Tukey whiskers (median, Q1, Q3, lower/upper whisker at Q1 - 1.5*IQR /
# Q3 + 1.5*IQR clipped to data extent) for each
# (venue, l2_or_dc, day_type, status) group. R renders these directly with
# geom_boxplot(stat = "identity"), which sidesteps having to ship a >6 M-row
# CSV to R and lets the box plot draw instantly.
#
# An "Overall" venue is added by pooling all venues' station-days for the
# given charger type; an "All" day_type row is added by pooling weekdays
# and weekends so the R script's default (no day-type split) averages
# across all station-days.
#
# Input feathers come from:
#   sunplots/sunplot_dfs/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/
#       random_<seed>/<matlab_results_date>/<L2|DC>_<venue>_with_all_info_complete_patterns_df.feather
#
# Output layout (per charger type):
#   data/<cluster_algorithm>/random_<seed>/<matlab_results_date>/
#       <L2|DC>_station_day_box_stats.{feather,csv}
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026
# %%
from pathlib import Path

import numpy as np
import pandas as pd
from matplotlib.cbook import boxplot_stats

# ---- User Inputs ----
# Keep aligned with the R script's venue_levels (minus "Overall", which is
# added synthetically here).
L2_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
DC_VENUES = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']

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

SUNPLOT_DFS_ROOT = (
    Path(__file__).resolve().parents[1]
    / "sunplots"
    / "sunplot_dfs"
    / cluster_algorithm
    / "by_venue"
)

OUTPUT_ROOT = (
    Path(__file__).resolve().parent
    / "data"
    / cluster_algorithm
    / f"random_{random_number_seed}"
    / matlab_results_date
)

# percent_0 -> "NO" (Not Occupied), percent_1 -> "CH" (Charging),
# percent_2 -> "CNC" (Connected Not Charging). Matches the R bar-chart's
# label_to_status helper so downstream color scales/legends line up.
STATUS_LABEL = {0: "NO", 1: "CH", 2: "CNC"}


def _input_feather_path(l2_or_dc: str, venue: str) -> Path:
    return (
        SUNPLOT_DFS_ROOT
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
        / f"{l2_or_dc}_{venue}_with_all_info_complete_patterns_df.feather"
    )


def _load_venue_hours_df(l2_or_dc: str, venue: str) -> pd.DataFrame | None:
    in_path = _input_feather_path(l2_or_dc, venue)
    if not in_path.exists():
        print(f"⚠️  Missing input for {l2_or_dc} {venue}: {in_path}. Skipping.")
        return None

    df = pd.read_feather(str(in_path))[
        ["station_id", "day_type", "percent_0", "percent_1", "percent_2"]
    ].copy()

    # percent columns sum to 100 for every row -> convert to hours per day.
    scale = 24.0 / 100.0
    df["NO"] = df["percent_0"] * scale
    df["CH"] = df["percent_1"] * scale
    df["CNC"] = df["percent_2"] * scale
    df = df[["station_id", "day_type", "NO", "CH", "CNC"]]
    df["venue"] = venue
    df["l2_or_dc"] = l2_or_dc
    return df


def _boxplot_stats(values: np.ndarray) -> dict[str, float]:
    """5-number summary with Tukey whiskers matching ggplot's geom_boxplot."""
    # matplotlib.cbook.boxplot_stats is the same routine plt.boxplot uses;
    # whislo/whishi are Q1/Q3 -/+ 1.5*IQR clipped to data extent (Tukey).
    s = boxplot_stats(values, whis=1.5)[0]
    return {
        "ymin": float(s["whislo"]),
        "lower": float(s["q1"]),
        "middle": float(s["med"]),
        "upper": float(s["q3"]),
        "ymax": float(s["whishi"]),
        "mean": float(s["mean"]),
        "n": int(values.size),
    }


def _summarize(df: pd.DataFrame, venue_label: str, l2_or_dc: str) -> list[dict]:
    """Compute boxplot stats for every (day_type + "All") x status combo."""
    rows: list[dict] = []
    day_type_groups: list[tuple[str, pd.DataFrame]] = [
        (str(day_type), sub) for day_type, sub in df.groupby("day_type", sort=False)
    ]
    day_type_groups.append(("All", df))
    for day_type, sub in day_type_groups:
        if sub.empty:
            continue
        n_stations = int(sub["station_id"].nunique())
        for status in ("CH", "CNC", "NO"):
            values = sub[status].to_numpy(dtype=np.float64)
            if values.size == 0:
                continue
            stats = _boxplot_stats(values)
            rows.append({
                "l2_or_dc": l2_or_dc,
                "venue": venue_label,
                "day_type": day_type,
                "status": status,
                **stats,
                "n_stations": n_stations,
            })
    return rows


def build_station_day_box_stats(l2_or_dc: str, venues: list[str]) -> pd.DataFrame:
    frames: list[pd.DataFrame] = []
    rows: list[dict] = []
    for venue in venues:
        venue_df = _load_venue_hours_df(l2_or_dc, venue)
        if venue_df is not None and not venue_df.empty:
            frames.append(venue_df)
            rows.extend(_summarize(venue_df, venue, l2_or_dc))

    if not frames:
        raise RuntimeError(
            f"No input data found for any {l2_or_dc} venue. "
            f"Check that {SUNPLOT_DFS_ROOT} exists and is populated."
        )

    # Pool all venues' station-days for the "Overall" venue panel.
    combined = pd.concat(frames, ignore_index=True)
    rows.extend(_summarize(combined, "Overall", l2_or_dc))

    out_df = pd.DataFrame(rows)
    OUTPUT_ROOT.mkdir(parents=True, exist_ok=True)
    stem = f"{l2_or_dc}_station_day_box_stats"
    out_df.to_feather(str(OUTPUT_ROOT / f"{stem}.feather"))
    out_df.to_csv(str(OUTPUT_ROOT / f"{stem}.csv"), index=False)
    total_station_days = int(
        out_df.loc[
            (out_df["venue"] == "Overall") & (out_df["day_type"] == "All") & (out_df["status"] == "CH"),
            "n",
        ].iloc[0]
    )
    print(
        f"✅ Wrote {l2_or_dc} box-plot summary stats ({len(out_df)} rows; "
        f"{total_station_days:,} pooled station-days) -> {OUTPUT_ROOT}"
    )
    return out_df


if __name__ == "__main__":
    build_station_day_box_stats("L2", L2_VENUES)
    build_station_day_box_stats("DC", DC_VENUES)

# %%

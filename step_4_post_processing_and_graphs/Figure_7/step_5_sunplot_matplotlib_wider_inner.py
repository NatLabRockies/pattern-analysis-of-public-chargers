# This script uses matplotlib's nested-pie API to create a sunburst plot
#
# It reads the cached <venue>_sunplot_df.feather files under sunplot_dfs/,
# building any missing ones (via _build_sunplot_df) from the outputs of
# steps 1-4 in this folder. Existing caches are always reused, so delete
# them after re-running steps 1-4 for the same matlab_results_date.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import sys
import datetime as dt
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches

# Use Helvetica everywhere in this script, matching the plotly version. Set
# both `font.family` and `font.sans-serif` so any text element that falls
# back to the rcParam font (titles, axis labels, etc.) also gets Helvetica.
plt.rcParams["font.family"] = "Helvetica"
plt.rcParams["font.sans-serif"] = ["Helvetica", "Arial", "DejaVu Sans"]
# matplotlib draws hatch marks as stroked paths -- for the '.' hatch this
# means each dot is a tiny filled circle whose visible diameter scales
# with `hatch.linewidth`. The default (1.0) renders almost-invisible
# pinpricks at our output resolution; bumping it to 3.0 gives the
# weekend dot pattern enough visual weight to read clearly against the
# light-tier wedge colors without obscuring the wedge fill underneath.
plt.rcParams["hatch.linewidth"] = 4.0

# Make step_4_post_processing_and_graphs/ importable so we can reuse the
# shared constants and behavior-type loader.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from constants import L2_DF_ORDER, DC_DF_ORDER  # noqa: E402
from utilities import _load_behavior_types  # noqa: E402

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
profile_data_date = _current_results["profile_data_date"]

BEHAVIOR_TYPE = "behavior_type"
CLUSTER = "Cluster"
WEEKDAY = "Weekday"
WEEKEND = "Weekend"
DATE = dt.datetime.today().strftime("%m_%d_%Y")
DATA_DATE = profile_data_date

# Cached sunplot dataframes (relative to this script's directory), keyed off
# matlab_results_date.
SUNPLOT_DFS_ROOT = "sunplot_dfs/" + cluster_algorithm + "/by_venue"


def _sunplot_df_dir(l2_or_dc, venue):
    path = (
        Path(SUNPLOT_DFS_ROOT)
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


# Step 3 venue_data feathers (per-venue cleaned profiles).
VENUE_DATA_DIR = (
    Path(__file__).resolve().parents[3]
    / "step_3_pattern_analysis_using_matlab"
    / "pattern_analysis_results"
    / "step_1_prep_profile_data_for_matlab_pattern_analysis"
    / "venue_data"
    / DATA_DATE
)

# All three scripts that produce these feathers stamp their outputs with
# matlab_results_date, so a single date locates everything.
def _detailed_cluster_data_dir(l2_or_dc, venue):
    return (
        Path("../detailed_cluster_plots/data/" + cluster_algorithm + "/by_venue")
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )


def _day_type_data_dir(l2_or_dc, venue):
    return (
        Path("data/" + cluster_algorithm + "/by_venue")
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )


def _example_patterns_data_dir(l2_or_dc, venue):
    # Per-venue "with cluster info" feathers are now produced locally by
    # step_4_create_pattern_df_with_cluster_info_all_venues.py.
    return (
        Path("data/" + cluster_algorithm + "/by_venue")
        / f"{l2_or_dc}_{venue}"
        / f"random_{random_number_seed}"
        / matlab_results_date
    )



# Per-venue cluster -> behavior type tables written by
# step_3_calculate_cluster_behavior_types.py.
L2_VENUE_DFS = [_load_behavior_types("L2", venue) for venue in L2_DF_ORDER]
DC_VENUE_DFS = [_load_behavior_types("DC", venue) for venue in DC_DF_ORDER]

# Each L2 behavior type has three brightness tiers used for the three rings
# of the sunburst plot (outer to inner): base, lighter, even lighter. The
# 7 base hues follow rainbow order (red -> orange -> yellow -> green ->
# blue -> indigo -> violet) and the dictionary is ordered to match the
# legend order in LEGEND_BEHAVIOR_TYPES_BY_CHARGER, so the legend reads as
# a rainbow gradient top to bottom. The "Extended" variants share the same
# hue as their non-extended sibling (Early Morning / Extended Early
# Morning both red; Evening / Extended Evening both green) so the
# relationship reads visually; the extended shade is a clearly lighter
# version of the base hue.
L2_COLORS = {
    "Early Morning":          '#ff595e',  # red
    "Extended Early Morning": '#ffb3b6',  # lighter red
    "Morning":                '#ff924c',  # orange
    "All Day":                '#ffca3a',  # yellow
    "Evening":                '#8ac926',  # green
    "Extended Evening":       '#c8e896',  # lighter green
    "Overnight":              '#1982c4',  # blue
    "Always Connected":       '#9d4edd',  # bright violet
    "Sparse":                 '#a487c0',  # muted dusty purple
}
L2_LIGHTER_COLORS = {
    "Early Morning":          '#ff9396',
    "Extended Early Morning": '#ffced0',
    "Morning":                '#ffb88a',
    "All Day":                '#ffdd7f',
    "Evening":                '#b3dc72',
    "Extended Evening":       '#dbf0bb',
    "Overnight":              '#69aed9',
    "Always Connected":       '#c084e8',
    "Sparse":                 '#c2b0d4',
}
L2_EVEN_LIGHTER_COLORS = {
    "Early Morning":          '#ffc5c7',
    "Extended Early Morning": '#ffe4e5',
    "Morning":                '#ffd9c0',
    "All Day":                '#ffecba',
    "Evening":                '#d6ecb3',
    "Extended Evening":       '#ecf7da',
    "Overnight":              '#afd3ea',
    "Always Connected":       '#dfc1f3',
    "Sparse":                 '#dbd1e6',
}
# DC behavior types use a separate, distinguishable palette. "Unclassified"
# is rendered in gray so it is visually obvious that those clusters did not
# match any of the defined DC behavior types.
DC_COLORS = {
    "Low-frequency Sparse": '#6a4c93',
    "High-frequency Sparse": '#ff595e',
    "Unclassified": '#999999',
}
DC_LIGHTER_COLORS = {
    "Low-frequency Sparse": '#8c6aa8',
    "High-frequency Sparse": '#ff7a7e',
    "Unclassified": '#bbbbbb',
}
DC_EVEN_LIGHTER_COLORS = {
    "Low-frequency Sparse": '#b89cc4',
    "High-frequency Sparse": '#ff9aa0',
    "Unclassified": '#dddddd',
}
COLORS_DICTIONARY = {**L2_COLORS, **DC_COLORS}
LIGHTER_COLORS_DICTIONARY = {**L2_LIGHTER_COLORS, **DC_LIGHTER_COLORS}
EVEN_LIGHTER_COLORS_DICTIONARY = {**L2_EVEN_LIGHTER_COLORS, **DC_EVEN_LIGHTER_COLORS}

# Pretty subplot titles for each venue identifier.
VENUE_TITLE_LABELS = {
    "Business": "Business",
    "Fleet": "Fleet",
    "Govt": "Govt. Office",
    "Hotel": "Hotel",
    "Leisure": "Leisure",
    "Med": "Med. or Educ.",
    "Parking": "Parking",
    "Retail": "Retail",
    "Travel": "Travel",
}

# Behavior-type legend ordering per charger type. Anything that shows up in
# the actual data but is missing here will simply be skipped from the legend.
LEGEND_BEHAVIOR_TYPES_BY_CHARGER = {
    "L2": [
        "Early Morning",
        "Extended Early Morning",
        "Morning",
        "All Day",
        "Evening",
        "Extended Evening",
        "Overnight",
        "Always Connected",
        "Sparse",
    ],
    "DC": ["Low-frequency Sparse", "High-frequency Sparse", "Unclassified"],
}


def is_convertible_to_float(value):
    try:
        float(value)
        return True
    except ValueError:
        return False


def _build_sunplot_df(l2_or_dc, venue, venue_behavior_types):
    """Construct the sunplot dataframe from the three upstream feathers.

    Reads:
      - percent_size_of_clusters_<l2_or_dc>_<venue>.feather (step_2_create_dfs_for_detailed_cluster_plots.py)
      - day_type_percentages_<l2_or_dc>_<venue>.feather    (step_1_weekday_vs_weekend)
      - <l2_or_dc>_<venue>_with_cluster_info_complete_patterns_df.feather (step_4_create_pattern_df_with_cluster_info_all_venues.py)
    All three are located via matlab_results_date.
    """
    detailed_dir = _detailed_cluster_data_dir(l2_or_dc, venue)
    day_type_dir = _day_type_data_dir(l2_or_dc, venue)
    example_dir = _example_patterns_data_dir(l2_or_dc, venue)

    example_path = example_dir / (l2_or_dc + "_" + venue + "_with_cluster_info_complete_patterns_df.feather")
    percent_clusters_path = detailed_dir / ("percent_size_of_clusters_" + l2_or_dc + "_" + venue + ".feather")
    day_type_path = day_type_dir / ("day_type_percentages_" + l2_or_dc + "_" + venue + ".feather")

    if not example_path.exists():
        raise FileNotFoundError(
            f"Missing input feather {example_path}. Run "
            "step_4_create_pattern_df_with_cluster_info_all_venues.py "
            "(see sunplots/README.md, step 1) before re-running this sunplot script."
        )
    if not percent_clusters_path.exists():
        raise FileNotFoundError(
            f"Missing input feather {percent_clusters_path}. Run "
            "step_2_create_dfs_for_detailed_cluster_plots.py "
            "(see sunplots/README.md, step 1) before re-running this sunplot script."
        )
    if not day_type_path.exists():
        raise FileNotFoundError(
            f"Missing input feather {day_type_path}. Run "
            "step_1_weekday_vs_weekend.py (see sunplots/README.md, step 1) before "
            "re-running this sunplot script."
        )

    overall_pattern_df = pd.read_feather(str(example_path))
    percent_clusters_df = pd.read_feather(str(percent_clusters_path))
    percent_day_type_clusters_df = pd.read_feather(str(day_type_path))

    # Vectorized replacement for the previous row-wise apply(calculate_percentages).
    # Identify the per-minute occupancy columns once (their names are numeric strings),
    # then count 0/1/2 occurrences across all rows in NumPy.
    numeric_cols = [c for c in overall_pattern_df.columns if is_convertible_to_float(c)]
    arr = overall_pattern_df[numeric_cols].to_numpy()
    total_count = arr.shape[1]
    if total_count > 0:
        scale = 100.0 / total_count
        overall_pattern_df['percent_0'] = (arr == 0).sum(axis=1) * scale
        overall_pattern_df['percent_1'] = (arr == 1).sum(axis=1) * scale
        overall_pattern_df['percent_2'] = (arr == 2).sum(axis=1) * scale
    else:
        overall_pattern_df['percent_0'] = 0
        overall_pattern_df['percent_1'] = 0
        overall_pattern_df['percent_2'] = 0
    overall_pattern_df['start_date'] = pd.to_datetime(overall_pattern_df['start_date'])
    overall_pattern_df['day_type'] = overall_pattern_df['start_date'].apply(
        lambda d: WEEKDAY if d.weekday() < 5 else WEEKEND
    )
    overall_pattern_df.to_feather(
        str(_sunplot_df_dir(l2_or_dc, venue)
            / (l2_or_dc + "_" + venue + "_with_all_info_complete_patterns_df.feather"))
    )

    output_dataframe = pd.DataFrame(columns=['Label', 'ID', 'Parents', 'Value', 'shapes', 'colors'])
    for behavior_type in venue_behavior_types[BEHAVIOR_TYPE].unique():
        color = COLORS_DICTIONARY[behavior_type]
        lighter_color = LIGHTER_COLORS_DICTIONARY[behavior_type]
        even_lighter_color = EVEN_LIGHTER_COLORS_DICTIONARY[behavior_type]
        type_df = venue_behavior_types[venue_behavior_types[BEHAVIOR_TYPE] == behavior_type]
        behavior_type_pattern_df = overall_pattern_df[overall_pattern_df[BEHAVIOR_TYPE] == behavior_type]
        weekday_percent_0 = weekday_percent_1 = weekday_percent_2 = 0
        weekend_percent_0 = weekend_percent_1 = weekend_percent_2 = 0
        for day_type in [WEEKDAY, WEEKEND]:
            day_type_behavior_type_pattern_df = behavior_type_pattern_df[
                behavior_type_pattern_df['day_type'] == day_type
            ]
            if day_type == WEEKDAY:
                weekday_percent_0 = day_type_behavior_type_pattern_df['percent_0'].mean()
                weekday_percent_1 = day_type_behavior_type_pattern_df['percent_1'].mean()
                weekday_percent_2 = day_type_behavior_type_pattern_df['percent_2'].mean()
            if day_type == WEEKEND:
                weekend_percent_0 = day_type_behavior_type_pattern_df['percent_0'].mean()
                weekend_percent_1 = day_type_behavior_type_pattern_df['percent_1'].mean()
                weekend_percent_2 = day_type_behavior_type_pattern_df['percent_2'].mean()
        total_type_percent = 0
        weekday_overall_percent = 0
        weekday_type_numerator = 0
        weekday_type_denominator = 0
        weekend_overall_percent = 0
        weekend_type_numerator = 0
        weekend_type_denominator = 0
        for cluster in type_df[CLUSTER].unique():
            individual_cluster_percent = percent_clusters_df[str(cluster)].iloc[0]
            total_type_percent += individual_cluster_percent
            print(behavior_type, cluster, total_type_percent)
            for day_type in [WEEKDAY, WEEKEND]:
                single_day_type_percent = percent_day_type_clusters_df[
                    (percent_day_type_clusters_df[CLUSTER] == cluster)
                    & (percent_day_type_clusters_df['day_type'] == day_type)
                ]['Percent'].iloc[0]
                if day_type == WEEKDAY:
                    weekday_overall_percent += individual_cluster_percent * single_day_type_percent / 100
                    weekday_type_numerator += individual_cluster_percent * single_day_type_percent
                    weekday_type_denominator += individual_cluster_percent
                if day_type == WEEKEND:
                    weekend_overall_percent += individual_cluster_percent * single_day_type_percent / 100
                    weekend_type_numerator += individual_cluster_percent * single_day_type_percent
                    weekend_type_denominator += individual_cluster_percent

        output_dataframe.loc[len(output_dataframe), :] = [behavior_type + " " + str(round(total_type_percent)) + "%", behavior_type, "", total_type_percent, "", color]
        output_dataframe.loc[len(output_dataframe), :] = [WEEKDAY + " " + str(round(weekday_type_numerator / weekday_type_denominator)) + "%", behavior_type + "_" + WEEKDAY, behavior_type, weekday_overall_percent, "/", lighter_color]
        output_dataframe.loc[len(output_dataframe), :] = [WEEKEND + " " + str(round(weekend_type_numerator / weekend_type_denominator)) + "%", behavior_type + "_" + WEEKEND, behavior_type, weekend_overall_percent, ".", lighter_color]
        # N.O. = Not Occupied
        output_dataframe.loc[len(output_dataframe), :] = ["N.O." + " " + str(round(weekday_percent_0)) + "%", behavior_type + "_" + WEEKDAY + "_" + "0", behavior_type + "_" + WEEKDAY, weekday_overall_percent * weekday_percent_0 / 100, "", even_lighter_color]
        output_dataframe.loc[len(output_dataframe), :] = ["N.O." + " " + str(round(weekend_percent_0)) + "%", behavior_type + "_" + WEEKEND + "_" + "0", behavior_type + "_" + WEEKEND, weekend_overall_percent * weekend_percent_0 / 100, "", even_lighter_color]
        # CH. = Charging
        output_dataframe.loc[len(output_dataframe), :] = ["CH. " + str(round(weekday_percent_1)) + "%", behavior_type + "_" + WEEKDAY + "_" + "1", behavior_type + "_" + WEEKDAY, weekday_overall_percent * weekday_percent_1 / 100, "", even_lighter_color]
        output_dataframe.loc[len(output_dataframe), :] = ["CH. " + str(round(weekend_percent_1)) + "%", behavior_type + "_" + WEEKEND + "_" + "1", behavior_type + "_" + WEEKEND, weekend_overall_percent * weekend_percent_1 / 100, "", even_lighter_color]
        # C.N.C. = Connected Not Charging
        output_dataframe.loc[len(output_dataframe), :] = ["C.N.C. " + str(round(weekday_percent_2)) + "%", behavior_type + "_" + WEEKDAY + "_" + "2", behavior_type + "_" + WEEKDAY, weekday_overall_percent * weekday_percent_2 / 100, "", even_lighter_color]
        output_dataframe.loc[len(output_dataframe), :] = ["C.N.C " + str(round(weekend_percent_2)) + "%", behavior_type + "_" + WEEKEND + "_" + "2", behavior_type + "_" + WEEKEND, weekend_overall_percent * weekend_percent_2 / 100, "", even_lighter_color]

    return output_dataframe

# When True, the behavior-type slices in every venue's sunburst are laid
# out in the same order as `LEGEND_BEHAVIOR_TYPES_BY_CHARGER` -- i.e. each
# venue's slices appear in legend order rather than being sorted largest
# to smallest within that venue. Output files for the two orderings are
# written to separate subdirectories so they don't overwrite each other.
UNIFORM_ORDERING = True

# Output directory for the matplotlib plots. Kept separate from the plotly
# output directory so the two implementations don't overwrite each other.
PLOTS_ROOT = Path("plots") / cluster_algorithm / "matplotlib_wider_inner"


def _output_dir(uniform_ordering):
    ordering_subdir = "uniform_ordering" if uniform_ordering else "by_size"
    path = PLOTS_ROOT / f"random_{random_number_seed}" / DATE / ordering_subdir
    path.mkdir(parents=True, exist_ok=True)
    return path


# Visual tuning knobs. This script is designed to allow enlarged inner ring
# labels, so the inner ring is intentionally given the bulk of the radial
# budget. Setting INNER_WIDTH == INNER_RADIUS
# fills the inner ring all the way to the origin (no donut hole).
INNER_RADIUS = 1.0                 # outer edge of inner ring
INNER_WIDTH = INNER_RADIUS         # fill to center -- no hole
OUTER_RADIUS = INNER_RADIUS + 0.30 # outer ring extends past inner
OUTER_WIDTH = 0.30                 # outer ring radial thickness (narrow)

# Font sizes are tuned for the 3x3 combined figure below; the per-venue
# helper bumps them up further since each plot gets the full canvas.
INNER_FONT_SIZE = 28
OUTER_FONT_SIZE = 20
SUBTITLE_FONT_SIZE = 22
LEGEND_FONT_SIZE = 24
VENUE_TITLE_FONT_SIZE = 30
VENUE_TITLE_FONT_SIZE_INDIVIDUAL = 42

INNER_FONT_SIZE_INDIVIDUAL = 48
OUTER_FONT_SIZE_INDIVIDUAL = 32

# Hatch pattern for weekend slices. matplotlib renders hatches in the
# patch's edgecolor; we set both below to white so weekend wedges read
# as "colored wedge with white dots". The number of repeated `.`
# characters controls dot DENSITY -- each extra `.` adds another pass
# of the dot pattern at higher frequency, packing the dots closer
# together. A single `.` gives the sparsest (widest-spaced) layout;
# `..` is moderately dense, `...` is dense. We use a single `.` here
# so the dots read as discrete marks rather than a stippled fill.
WEEKEND_HATCH = "."
WEEKEND_HATCH_COLOR = "white"

# Slice-label display overrides. Behavior-type names from upstream can be
# long (e.g. "Extended Early Morning"); shorten them just for the inner ring
# labels so they fit better in narrow wedges. The legend still uses the full
# names from LEGEND_BEHAVIOR_TYPES_BY_CHARGER.
SLICE_LABEL_DISPLAY_OVERRIDES = {
    "Extended Early Morning": "Ext. Early Morning",
    "Extended Evening": "Ext. Evening",
}

# Label rendering controls. These mimic plotly-style behavior where larger
# wedges can carry larger text and labels can follow the radial direction.
USE_DYNAMIC_LABEL_FONTS = True
# Label orientation mode (mimics plotly's `insidetextorientation`):
#   "auto"        -> tangential when wedge span >= LABEL_RADIAL_THRESHOLD_DEG,
#                    otherwise radial (text reads along the radius)
#   "tangential"  -> always along the arc
#   "radial"      -> always along the radius (spoke direction)
#   "horizontal"  -> never rotate (always upright)
LABEL_ORIENTATION_MODE = "auto"
# Wedge angle (degrees) at/above which we keep tangential text in "auto" mode.
# Below this, the slice is too narrow tangentially to fit text along the arc,
# so we switch to radial -- giving the label the full radial extent to use.
LABEL_RADIAL_THRESHOLD_DEG = 55.0

INNER_MIN_FONT_SIZE = 12
INNER_MAX_FONT_SIZE = INNER_FONT_SIZE
OUTER_MIN_FONT_SIZE = 5
OUTER_MAX_FONT_SIZE = OUTER_FONT_SIZE

# Where the OUTER-radial edge of each inner-ring label should sit, as a
# fraction of INNER_RADIUS. Labels are anchored by their outer edge (not
# their center) so every label hugs the rim regardless of its size or its
# slice's angular span -- otherwise a smaller (shrunk) label visually
# floats toward the center of the slice while a larger label, anchored at
# the same center radius, extends further outward and appears "closer to
# the rim". Lower this value to push labels further inward (e.g. 0.90),
# raise it (e.g. 0.98) to nudge them right up against the rim.
#
# Tangential labels (wide wedges) and radial labels (narrow wedges) get
# different values: radial labels live in much narrower wedges so their
# fitted size ends up small relative to the radial budget, and they need
# to be pushed almost all the way to the rim to read as "hugging the
# outer edge". Tangential labels in wider wedges naturally fill more of
# the radial budget and look better with a bit of breathing room from the
# rim.
INNER_LABEL_OUTER_EDGE_FRAC_TANGENTIAL = 0.85
# Capped at 1.0 (the inner-ring rim) so the label cannot spill into the
# outer ring. Going past 1.0 lets the trailing glyphs of small-wedge
# radial labels (e.g. Business "Evening 5%", Retail "Evening 8%")
# collide with the outer ring's own radial percentage labels (e.g.
# "76%", "79%"), since on those small wedges the outer ring's
# weekday/weekend labels are also radial and live at r ~ 1.03-1.27.
INNER_LABEL_OUTER_EDGE_FRAC_RADIAL = 1.00

# Outward radial shift (in data coords) applied to radial inner-ring
# labels AFTER positioning so the visible glyph ink sits right at the
# rim. matplotlib's `get_window_extent` returns the full typographic
# bbox -- which includes the font's left/right side-bearings plus a
# little advance-width padding after the last glyph -- so placing the
# bbox right edge exactly at r=INNER_RADIUS leaves the actual visible
# ink ending ~3-4% inside the rim. Shifting the anchor outward by a
# fraction of the inner radius closes that gap without letting the
# colored ink itself extend past the rim into the outer ring's fill.
# This is applied as a fixed data-coord offset (not a fraction of bbox
# width), so it costs the same number of pixels regardless of label
# length -- exactly matching the side-bearing geometry, which doesn't
# scale with string length.
INNER_RADIAL_LABEL_RIM_PADDING_COMPENSATION = 0.035


def _load_or_build_sunplot_df(l2_or_dc, venue, venue_behavior_types):
    """Return the cached sunplot dataframe, rebuilding it if it doesn't exist.

    The schema is the one written by _build_sunplot_df (rows for
    behavior_type / Weekday / Weekend, plus the occupancy rows which we
    ignore here).
    """
    sunplot_df_path = _sunplot_df_dir(l2_or_dc, venue) / (venue + "_sunplot_df.feather")
    if sunplot_df_path.exists():
        return pd.read_feather(str(sunplot_df_path))
    output_dataframe = _build_sunplot_df(l2_or_dc, venue, venue_behavior_types)
    output_dataframe.to_feather(str(sunplot_df_path))
    output_dataframe.to_csv(
        str(_sunplot_df_dir(l2_or_dc, venue) / (venue + "_sunplot_df.csv"))
    )
    return output_dataframe


def _extract_ring_data(sunplot_df, legend_order=None):
    """Pull the two rings we care about out of the cached dataframe.

    Returns (inner_rows, outer_rows) where each list element is a dict with
    everything needed to draw one wedge. `inner_rows` and `outer_rows` are
    aligned: outer_rows[2*i] is the Weekday slice of inner_rows[i] and
    outer_rows[2*i + 1] is the Weekend slice.

    If `legend_order` is provided, behavior types are emitted in that order
    (any behavior type not present in `legend_order` is appended after, in
    largest-to-smallest order, so unexpected categories still render).
    Otherwise behavior types are ordered largest to smallest, matching the
    plotly version's visual ordering.
    """
    inner_rows = []
    outer_rows = []
    # Rows in the cached feather are grouped 9 at a time per behavior type:
    # [type, weekday, weekend, type_W_0, type_E_0, type_W_1, type_E_1,
    #  type_W_2, type_E_2]. We only need the first three of each group.
    behavior_root_rows = sunplot_df.loc[sunplot_df["Parents"] == ""]
    size_sorted_ids = (
        behavior_root_rows.sort_values("Value", ascending=False)["ID"].tolist()
    )
    if legend_order is None:
        behavior_ids = size_sorted_ids
    else:
        present = set(size_sorted_ids)
        behavior_ids = [bt for bt in legend_order if bt in present]
        # Append any behavior types in the data but missing from the legend
        # order so we never silently drop a slice.
        behavior_ids += [bt for bt in size_sorted_ids if bt not in set(behavior_ids)]
    for behavior_type in behavior_ids:
        type_row = sunplot_df[sunplot_df["ID"] == behavior_type].iloc[0]
        weekday_row = sunplot_df[sunplot_df["ID"] == behavior_type + "_" + WEEKDAY].iloc[0]
        weekend_row = sunplot_df[sunplot_df["ID"] == behavior_type + "_" + WEEKEND].iloc[0]
        # Pull just the integer percentage out of the cached label
        # ("Sparse 21%" -> "21%") so the inner ring can show it on its own
        # line, and the outer ring shows only the day-type percentage.
        type_pct = type_row["Label"].rsplit(" ", 1)[-1]
        weekday_pct = weekday_row["Label"].rsplit(" ", 1)[-1]
        weekend_pct = weekend_row["Label"].rsplit(" ", 1)[-1]
        # The cached feather stores per-row color hex strings that were
        # baked in when the feather was first written, so it does NOT
        # automatically pick up later edits to COLORS_DICTIONARY /
        # EVEN_LIGHTER_COLORS_DICTIONARY. Re-look both up from the live
        # dicts here so palette changes take effect on the next render
        # without having to delete the cached feathers.
        inner_color = COLORS_DICTIONARY.get(behavior_type, type_row["colors"])
        outer_color = EVEN_LIGHTER_COLORS_DICTIONARY.get(
            behavior_type, weekday_row["colors"]
        )
        inner_rows.append({
            "id": behavior_type,
            "name": behavior_type,
            "pct_label": type_pct,
            "value": float(type_row["Value"]),
            "color": inner_color,
        })
        outer_rows.append({
            "id": behavior_type + "_" + WEEKDAY,
            "day_type": WEEKDAY,
            "pct_label": weekday_pct,
            "value": float(weekday_row["Value"]),
            "color": outer_color,
            "hatch": None,
        })
        outer_rows.append({
            "id": behavior_type + "_" + WEEKEND,
            "day_type": WEEKEND,
            "pct_label": weekend_pct,
            "value": float(weekend_row["Value"]),
            "color": outer_color,
            "hatch": WEEKEND_HATCH,
        })
    return inner_rows, outer_rows


def _clamp(x, lo, hi):
    return max(lo, min(hi, x))


def _font_size_for_span(span_deg, min_size, max_size, span_lo=12.0, span_hi=120.0):
    """Scale font size linearly from [span_lo, span_hi] degrees into [min, max]."""
    if span_hi <= span_lo:
        return max_size
    t = (span_deg - span_lo) / (span_hi - span_lo)
    t = _clamp(t, 0.0, 1.0)
    return min_size + t * (max_size - min_size)


def _normalize_rotation(rot):
    """Wrap a rotation angle into (-90, 90] so text never reads upside down."""
    while rot > 90.0:
        rot -= 180.0
    while rot <= -90.0:
        rot += 180.0
    return rot


def _label_orientation(angle_deg, span_deg):
    """Return (rotation_deg, is_radial) for a wedge.

    Mirrors plotly's `insidetextorientation='auto'`: when the wedge is wide
    enough tangentially (>= LABEL_RADIAL_THRESHOLD_DEG) we lay text along the
    arc (tangential -- maximizes legibility with multi-line labels); when the
    wedge is narrow tangentially we rotate the text to lie along the radius
    (radial -- gives the label the full radial extent of the wedge).
    """
    mode = LABEL_ORIENTATION_MODE
    if mode == "auto":
        mode = "tangential" if span_deg >= LABEL_RADIAL_THRESHOLD_DEG else "radial"
    if mode == "horizontal":
        return 0.0, False
    if mode == "radial":
        # Text baseline aligned with the radius at this angle. Lines of a
        # multi-line label would stack perpendicular to the text (i.e. across
        # the narrow tangential direction), so callers using this mode should
        # collapse multi-line labels to a single line.
        return _normalize_rotation(angle_deg), True
    # tangential
    return _normalize_rotation(angle_deg - 90.0), False


# Safety margin applied to the wedge bounds when fitting label text. Leaves a
# little padding inside the wedge so glyphs don't kiss the wedge edges.
LABEL_FIT_SAFETY_MARGIN = 0.88
# A more generous margin used specifically for inner-ring tangential
# labels. The default 0.88 is conservative enough that medium-span
# tangential labels (e.g. Hotel "Early Morning" at ~97 deg) end up
# shrunk noticeably even when there's near-full chord available. Raising
# this lets those labels keep more of their starting font size; the
# safety margin still prevents glyphs from kissing the wedge boundary.
INNER_TANGENTIAL_LABEL_FIT_SAFETY_MARGIN = 0.97
# Per-orientation margin for inner-ring RADIAL labels (e.g. Leisure
# "Evening"). DELIBERATELY > 1.0: for radial labels the binding
# constraint is the bbox HEIGHT against the wedge half-width at the
# bbox's inner-radial edge. matplotlib's get_window_extent returns the
# typographic line bbox -- font_size * line_height_ratio (~1.2 em),
# which includes leading and ascender/descender padding even when the
# label has no descenders. Our inner-ring labels ("Evening", "12%",
# "Morning", ...) are all cap-height + digits with no descenders, so
# the visible ink height is roughly cap-height ~0.72 em, only ~60% of
# the reported bbox height. Setting this margin above 1 lets the bbox
# extend a bit past the geometric wedge edge so the actual GLYPHS sit
# inside the wedge rather than being shrunk to fit the padded bbox.
# (For tangential text the binding dim is bbox WIDTH along the baseline
# -- much closer to actual ink width -- so no such inflation is needed.)
#
# The theoretical "ink just touches the wedge edge" value is
# line_height / cap_height ~ 1.20 / 0.72 ~ 1.67 for Helvetica. We use
# 1.60 to leave a sliver of breathing room between glyphs and wedge
# boundary while still letting radial labels grow close to their
# geometric maximum (set by `bbox_width ~ r_outer`, i.e. the radial
# length of the text approaching the radius itself).
INNER_RADIAL_LABEL_FIT_SAFETY_MARGIN = 1.60


def _get_renderer(fig):
    """Return a usable renderer for measuring text bounding boxes.

    On the Agg backend (used for savefig) this is available directly; on
    other backends a one-time draw forces a renderer to exist.
    """
    try:
        return fig.canvas.get_renderer()
    except (AttributeError, RuntimeError):
        fig.canvas.draw()
        return fig.canvas.get_renderer()


def _shrink_text_to_fit(ax, text_obj, label_radius, span_deg, ring_width,
                        is_radial, min_size):
    """Shrink `text_obj`'s fontsize until it fits inside its wedge.

    Because matplotlib's `get_window_extent` reports the axis-aligned bbox of
    rotated text, we temporarily set rotation to 0 while measuring so the
    bbox width/height correspond to the text's local x (along-baseline) and
    y (perpendicular-to-baseline) directions, then restore the rotation.

    For tangential text centered at `label_radius`, the text occupies the
    radial band [label_radius - h/2, label_radius + h/2]. The wedge narrows
    toward the center, so the limiting chord is the one at the inner edge of
    the text band, not at `label_radius` itself. We recompute that bound
    every iteration as `h` shrinks so we don't over-constrain (especially
    for the inner ring, where the wedge extends all the way to radius 0).
    For radial text the axes swap: the limiting chord depends on the text's
    width (which extends radially inward and outward from `label_radius`).
    """
    fig = ax.figure
    renderer = _get_renderer(fig)
    original_rotation = text_obj.get_rotation()
    text_obj.set_rotation(0)
    inv = ax.transData.inverted()
    span_rad = np.deg2rad(span_deg)
    sin_half_span = np.sin(span_rad / 2.0)
    current = text_obj.get_fontsize()
    for _ in range(12):
        bbox_disp = text_obj.get_window_extent(renderer=renderer)
        bbox_data = bbox_disp.transformed(inv)
        w = bbox_data.width
        h = bbox_data.height
        if w <= 0 or h <= 0:
            break
        if is_radial:
            # Text reads along the radius: width spans the radial direction,
            # height spans tangentially. The text band on the radius runs
            # from (label_radius - w/2) to (label_radius + w/2); the narrow
            # end limits the tangential height to that chord.
            inner_edge = max(0.0, label_radius - w / 2.0)
            inner_chord = 2.0 * inner_edge * sin_half_span
            max_w = ring_width * LABEL_FIT_SAFETY_MARGIN
            max_h = inner_chord * LABEL_FIT_SAFETY_MARGIN
        else:
            # Tangential text: height is radial, width is tangential. The
            # text's inner radial extent is (label_radius - h/2), so the
            # chord there bounds the text width.
            inner_edge = max(0.0, label_radius - h / 2.0)
            inner_chord = 2.0 * inner_edge * sin_half_span
            max_w = inner_chord * LABEL_FIT_SAFETY_MARGIN
            max_h = ring_width * LABEL_FIT_SAFETY_MARGIN
        if max_w <= 0 or max_h <= 0:
            # Wedge has effectively no room; clamp to min size and exit.
            text_obj.set_fontsize(min_size)
            break
        if w <= max_w and h <= max_h:
            break
        scale = min(max_w / w, max_h / h)
        # Multiply by a touch under 1.0 so we make real progress each pass
        # even when scale rounds up to ~1 due to fontsize quantization.
        new_size = max(min_size, current * scale * 0.97)
        if new_size >= current - 0.1:
            new_size = max(min_size, current - 0.5)
        text_obj.set_fontsize(new_size)
        current = new_size
        if current <= min_size + 1e-6:
            break
    text_obj.set_rotation(original_rotation)


def _fit_label_outer_anchored(ax, text_obj, angle_deg, span_deg, r_outer,
                              is_radial, min_size):
    """Shrink + reposition a label so its outer-radial edge sits at r_outer.

    Used for inner-ring labels so every label visually hugs the outer rim,
    independent of font size or slice span. With center-anchored labels, a
    bigger label extends further outward from the same center radius than a
    smaller one does, which makes smaller labels look "shifted toward the
    center" even though they share the same anchor point.

    For RADIAL labels we use bisection on font size, since the greedy
    multiplicative shrink (`new_fs = current * scale`) badly overshoots
    when the height constraint depends on the width: at the starting
    fs, a long label has bbox width ~ r_outer, so `inner_edge =
    r_outer - w` collapses to near 0, the chord at that inner edge
    becomes tiny, and `max_h` becomes tiny too. The scale factor
    `min(max_w/w, max_h/h)` then divides by a tiny `max_h`, jumping
    fs all the way down to `min_size` -- even though a much larger fs
    would have given a much larger `inner_edge` and `max_h`, and would
    have fit comfortably. Bisecting on fs evaluates the actual
    constraint at each candidate size, finding the true largest fs
    that fits both width and height bounds simultaneously.

    For TANGENTIAL labels (multi-line, wider wedges) the original
    iterative shrink works well, so we keep it for that branch.

    Once the final fs is settled, the bbox is remeasured and the
    label is positioned so its outer-radial edge sits at r_outer
    (plus the rim-padding compensation for radial labels).
    """
    fig = ax.figure
    renderer = _get_renderer(fig)
    original_rotation = text_obj.get_rotation()
    text_obj.set_rotation(0)
    inv = ax.transData.inverted()
    span_rad = np.deg2rad(span_deg)
    sin_half_span = np.sin(span_rad / 2.0)
    rad = np.deg2rad(angle_deg)
    cos_a = np.cos(rad)
    sin_a = np.sin(rad)
    current = text_obj.get_fontsize()

    if is_radial:
        # ---- Bisection on fs for radial labels ----
        max_w = r_outer * LABEL_FIT_SAFETY_MARGIN

        def _radial_fits(fs):
            text_obj.set_fontsize(fs)
            bb = text_obj.get_window_extent(renderer=renderer).transformed(inv)
            w, h = bb.width, bb.height
            if w <= 0 or h <= 0:
                return False
            if w > max_w:
                return False
            inner_edge = max(0.0, r_outer - w)
            # Inner edge of the bbox is a flat segment perpendicular to
            # the spoke, so the half-extent perpendicular to the spoke
            # at that radius is inner_edge * tan(half_span), not
            # sin(half_span).
            inner_wedge_extent = 2.0 * inner_edge * np.tan(span_rad / 2.0)
            max_h = inner_wedge_extent * INNER_RADIAL_LABEL_FIT_SAFETY_MARGIN
            return h <= max_h

        starting_fs = current
        # Quick out: if the starting size already fits, use it.
        if _radial_fits(starting_fs):
            best_fs = starting_fs
        else:
            lo, hi = min_size, starting_fs
            # Floor check: if even min_size doesn't fit, clamp there.
            if not _radial_fits(lo):
                best_fs = lo
            else:
                # Standard bisection: invariant lo always fits, hi never fits.
                for _ in range(14):
                    if hi - lo <= 0.25:
                        break
                    mid = (lo + hi) / 2.0
                    if _radial_fits(mid):
                        lo = mid
                    else:
                        hi = mid
                best_fs = lo
        # Apply final size and reposition based on its actual bbox.
        text_obj.set_fontsize(best_fs)
        bb = text_obj.get_window_extent(renderer=renderer).transformed(inv)
        radial_extent = bb.width
        anchor_r = max(0.0, r_outer - radial_extent / 2.0
                       + INNER_RADIAL_LABEL_RIM_PADDING_COMPENSATION)
        text_obj.set_position((anchor_r * cos_a, anchor_r * sin_a))
        text_obj.set_rotation(original_rotation)
        return

    # ---- Iterative shrink for tangential labels ----
    # Tangential labels (wide wedges, multi-line "Name\nN%") use the
    # original iterative greedy shrink. The constraints there are
    # well-behaved -- max_h is just r_outer (the full inner ring radial
    # extent), so it doesn't collapse as the label shrinks -- so the
    # multiplicative scale doesn't overshoot the way it does for radial.
    num_lines = max(1, text_obj.get_text().count("\n") + 1)
    at_min_size = False
    for _ in range(15):
        bbox_disp = text_obj.get_window_extent(renderer=renderer)
        bbox_data = bbox_disp.transformed(inv)
        w = bbox_data.width
        h = bbox_data.height
        if w <= 0 or h <= 0:
            break
        # For tangential text, height spans the radial direction.
        radial_extent = h
        # Reposition so the outer-radial edge of the bbox sits at r_outer.
        # This MUST be the last position update at the current fontsize so
        # the rendered text's outer edge lands at r_outer.
        anchor_r = max(0.0, r_outer - radial_extent / 2.0)
        text_obj.set_position((anchor_r * cos_a, anchor_r * sin_a))
        # For tangential labels with N lines, the binding chord is at the
        # inner edge of just the TOP (outermost) line rather than the
        # inner edge of the full bbox -- the top line is the only one
        # whose length equals the bbox width, and it sits at the outer
        # end where the wedge is wider. For N=1 this collapses to the
        # chord at the bbox's own inner radial edge.
        top_line_inner_edge = max(0.0, r_outer - radial_extent / num_lines)
        top_line_chord = 2.0 * top_line_inner_edge * sin_half_span
        # Inner-ring tangential labels use a looser safety margin so
        # medium-span labels aren't shrunk well below the available
        # chord. (Outer-ring labels still use the conservative global
        # margin via `_shrink_text_to_fit`.)
        max_w = top_line_chord * INNER_TANGENTIAL_LABEL_FIT_SAFETY_MARGIN
        max_h = r_outer * INNER_TANGENTIAL_LABEL_FIT_SAFETY_MARGIN
        if max_w <= 0:
            text_obj.set_fontsize(min_size)
            if not at_min_size:
                at_min_size = True
                current = min_size
                continue
            break
        if w <= max_w and h <= max_h:
            break
        if at_min_size:
            break
        scale = min(max_w / w, max_h / h)
        new_size = max(min_size, current * scale * 0.97)
        if new_size >= current - 0.1:
            new_size = max(min_size, current - 0.5)
        text_obj.set_fontsize(new_size)
        current = new_size
        if current <= min_size + 1e-6:
            # Just hit min_size. Loop again so we remeasure the bbox at
            # the new (smaller) font size and reposition the label
            # accordingly -- otherwise the position is based on the
            # pre-shrink (larger) bbox and the rendered outer edge sits
            # inside r_outer.
            at_min_size = True
            continue
    text_obj.set_rotation(original_rotation)


def _draw_nested_pie(ax, inner_rows, outer_rows,
                     inner_font_size=INNER_FONT_SIZE,
                     outer_font_size=OUTER_FONT_SIZE,
                     show_outer_pct_inside_wedge=True):
    """Render a single nested-pie figure (one venue) on `ax`.

    The two rings are drawn with separate ax.pie() calls. They share a start
    angle and direction, and (by construction) the same total value, so their
    boundaries line up exactly even though each ring has its own wedge count.
    """
    inner_values = [row["value"] for row in inner_rows]
    inner_colors = [row["color"] for row in inner_rows]
    outer_values = [row["value"] for row in outer_rows]
    outer_colors = [row["color"] for row in outer_rows]

    # --- inner ring -----------------------------------------------------
    # startangle=180 places the leading edge of the first (largest) slice at
    # 9 o'clock; counterclock=False then sweeps subsequent slices clockwise
    # from there (over the top, down the right, and back around).
    inner_wedges, _ = ax.pie(
        inner_values,
        radius=INNER_RADIUS,
        colors=inner_colors,
        startangle=180,
        counterclock=False,
        wedgeprops=dict(width=INNER_WIDTH, edgecolor="white", linewidth=1.5),
    )

    # --- outer ring -----------------------------------------------------
    # Match the inner ring's start angle so the two rings stay aligned.
    outer_wedges, _ = ax.pie(
        outer_values,
        radius=OUTER_RADIUS,
        colors=outer_colors,
        startangle=180,
        counterclock=False,
        wedgeprops=dict(width=OUTER_WIDTH, edgecolor="white", linewidth=1.0),
    )
    # Apply weekend hatching wedge-by-wedge. set_hatch() on a Wedge patch
    # uses the wedge's edgecolor for the hatch marks, so force the edge to
    # WEEKEND_HATCH_COLOR (white) for hatched wedges. The wedge boundary
    # then matches the white separators between every other wedge, with
    # only the dot pattern visually distinguishing weekend slices.
    for wedge, row in zip(outer_wedges, outer_rows):
        if row["hatch"] is not None:
            wedge.set_hatch(row["hatch"])
            wedge.set_edgecolor(WEEKEND_HATCH_COLOR)
            wedge.set_linewidth(1.0)

    # Lock the axes scale BEFORE positioning any labels. Both ax.pie() calls
    # above mutate the axes limits, and font size is fixed in points while
    # bbox extents in data coords scale inversely with the axes range. If we
    # measure label bboxes before the limits are final, the labels end up
    # positioned at the wrong data-coord radius once the limits expand --
    # the offset is proportional to bbox width, so longer/larger labels
    # drift further from the rim than shorter ones.
    ax.set(aspect="equal")
    ax.set_xlim(-OUTER_RADIUS - 0.25, OUTER_RADIUS + 0.25)
    ax.set_ylim(-OUTER_RADIUS - 0.25, OUTER_RADIUS + 0.25)

    # Inner-ring labels: two lines, "Name" then "N%", anchored so the
    # OUTER edge of each label sits at INNER_LABEL_OUTER_EDGE_FRAC_* the
    # inner ring radius (separate fractions for tangential vs radial text
    # -- see the constants for why). Anchoring by the outer edge (rather
    # than centering at a fixed radius) keeps every label hugging the rim
    # regardless of font size. Skip labels for very thin wedges (<3%) so
    # they don't collide with neighbors.
    for wedge, row in zip(inner_wedges, inner_rows):
        angle = (wedge.theta1 + wedge.theta2) / 2.0
        span = wedge.theta2 - wedge.theta1
        if span < 360 * 0.005:
            # Sub-0.5% slice -- the wedge itself is essentially invisible
            # so a label inside it would just be noise. Anything larger
            # than this we let the fit loop handle: it can shrink the
            # font all the way to INNER_MIN_FONT_SIZE.
            continue
        rot, is_radial = _label_orientation(angle, span)
        outer_edge_frac = (
            INNER_LABEL_OUTER_EDGE_FRAC_RADIAL if is_radial
            else INNER_LABEL_OUTER_EDGE_FRAC_TANGENTIAL
        )
        inner_label_outer_radius = INNER_RADIUS * outer_edge_frac
        # Provisional position; the fit pass below will reposition this
        # text so its outer-radial edge sits exactly at the target radius.
        provisional_radius = inner_label_outer_radius * 0.85
        x = provisional_radius * np.cos(np.deg2rad(angle))
        y = provisional_radius * np.sin(np.deg2rad(angle))
        # Start every label at the upper font size. The fit pass below
        # will shrink it if it doesn't fit, but never grow it past its
        # starting value -- so any span-based downscale here would just
        # leave labels smaller than necessary even when their slice has
        # plenty of room (e.g. tangential labels in large wedges that
        # never trigger any shrinkage).
        fs = inner_font_size
        # In radial mode the two lines of "Name\nN%" would stack across the
        # narrow tangential direction of the wedge -- collapse to a single
        # line so the label fits inside its slice.
        display_name = SLICE_LABEL_DISPLAY_OVERRIDES.get(row['name'], row['name'])
        if is_radial:
            label_text = f"{display_name} {row['pct_label']}"
        else:
            label_text = f"{display_name}\n{row['pct_label']}"
        text_obj = ax.text(
            x, y,
            label_text,
            ha="center", va="center",
            fontsize=fs, fontweight="bold",
            rotation=rot,
            rotation_mode="anchor",
        )
        _fit_label_outer_anchored(
            ax, text_obj,
            angle, span, inner_label_outer_radius, is_radial,
            INNER_MIN_FONT_SIZE,
        )

    # Outer-ring labels: percentage only for weekday slices. Place inside the
    # wedge when the slice is wide enough; if it doesn't fit, just drop the
    # label (no outside-the-ring fallback).
    outer_inside_radius = OUTER_RADIUS - OUTER_WIDTH / 2
    for wedge, row in zip(outer_wedges, outer_rows):
        if row["day_type"] != WEEKDAY:
            continue
        span = wedge.theta2 - wedge.theta1
        # Skip only truly invisible wedges; let `_shrink_text_to_fit`
        # handle small slices by shrinking the percent down to
        # OUTER_MIN_FONT_SIZE.
        if span < 360 * 0.005:
            continue
        angle = (wedge.theta1 + wedge.theta2) / 2.0
        x = outer_inside_radius * np.cos(np.deg2rad(angle))
        y = outer_inside_radius * np.sin(np.deg2rad(angle))
        # Start at the upper font size; the shrink loop below will pull
        # back only as far as actually needed for the wedge geometry.
        # Previously we pre-scaled `fs` with `_font_size_for_span`, which
        # linearly mapped span in [12, 120] deg onto [OUTER_MIN_FONT_SIZE,
        # outer_font_size]. That seeded medium-span wedges (e.g. 60 deg)
        # at ~12 pt even when they had room for the full 20 pt, and
        # since `_shrink_text_to_fit` only shrinks, the labels never
        # recovered. Now every label starts at max and the fit loop
        # decides when (if ever) to shrink.
        fs = outer_font_size
        rot, is_outer_radial = _label_orientation(angle, span)
        text_obj = ax.text(
            x, y, row["pct_label"],
            ha="center", va="center",
            fontsize=fs, fontweight="bold",
            rotation=rot,
            rotation_mode="anchor",
        )
        _shrink_text_to_fit(
            ax, text_obj,
            outer_inside_radius, span, OUTER_WIDTH, is_outer_radial,
            OUTER_MIN_FONT_SIZE,
        )


def _legend_handles(charger_type):
    """Return (behavior, day_type) legend handles for the figure-level legend.

    Split into two groups so the caller can place them as two stacked
    `fig.legend()` calls -- the first laying behavior-type swatches across
    two rows, the second putting the weekday / weekend convention on its
    own row beneath.
    """
    behavior_handles = []
    behavior_labels = []
    for label in LEGEND_BEHAVIOR_TYPES_BY_CHARGER[charger_type]:
        behavior_handles.append(mpatches.Patch(
            facecolor=COLORS_DICTIONARY[label],
            edgecolor="white",
        ))
        behavior_labels.append(label)
    # Day-type swatches use a neutral gray since each actual outer-ring
    # slice inherits its base behavior type's lighter color -- the legend
    # is just communicating the solid-vs-dotted convention.
    day_type_handles = [
        mpatches.Patch(facecolor="#bfbfbf", edgecolor="black"),
        # For the weekend swatch the hatch dots inherit the edgecolor, so
        # both the dots and the swatch border share WEEKEND_HATCH_COLOR;
        # losing the visible border is fine because the dot pattern
        # itself is what's being communicated.
        mpatches.Patch(
            facecolor="#bfbfbf", edgecolor=WEEKEND_HATCH_COLOR,
            hatch=WEEKEND_HATCH,
        ),
    ]
    day_type_labels = ["Weekday", "Weekend"]
    return behavior_handles, behavior_labels, day_type_handles, day_type_labels


def _behavior_legend_ncol(n_behaviors):
    """Number of columns so behavior swatches lay out in exactly two rows.

    matplotlib's `Legend` fills column-major, so passing
    `ncol = ceil(n / 2)` produces a top row of length `ncol` and a
    bottom row holding the remainder.
    """
    return (n_behaviors + 1) // 2


def plot_single_venue(charger_type, venue, venue_behavior_types,
                      uniform_ordering=UNIFORM_ORDERING):
    """Render and save a single-venue sunplot at high resolution."""
    sunplot_df = _load_or_build_sunplot_df(charger_type, venue, venue_behavior_types)
    legend_order = (
        LEGEND_BEHAVIOR_TYPES_BY_CHARGER[charger_type] if uniform_ordering else None
    )
    inner_rows, outer_rows = _extract_ring_data(sunplot_df, legend_order=legend_order)

    fig, ax = plt.subplots(figsize=(14, 14), dpi=200)
    _draw_nested_pie(
        ax, inner_rows, outer_rows,
        inner_font_size=INNER_FONT_SIZE_INDIVIDUAL,
        outer_font_size=OUTER_FONT_SIZE_INDIVIDUAL,
    )
    ax.set_title(
        VENUE_TITLE_LABELS.get(venue, venue),
        fontsize=VENUE_TITLE_FONT_SIZE_INDIVIDUAL, fontweight="bold", pad=20,
    )

    behavior_handles, behavior_labels, day_handles, day_labels = (
        _legend_handles(charger_type)
    )
    # Behavior swatches laid out in two rows (ncol = ceil(N/2)) just
    # above a single-row weekday/weekend legend. Two separate
    # `fig.legend()` calls is cleaner than padding a single legend with
    # invisible entries to get the same effect.
    legend_fontsize = LEGEND_FONT_SIZE + 6
    fig.legend(
        behavior_handles, behavior_labels,
        loc="lower center", bbox_to_anchor=(0.5, 0.05),
        ncol=_behavior_legend_ncol(len(behavior_handles)),
        frameon=False, fontsize=legend_fontsize,
        handlelength=3.4, handleheight=2.6, columnspacing=2.0,
    )
    fig.legend(
        day_handles, day_labels,
        loc="lower center", bbox_to_anchor=(0.5, 0.0),
        ncol=2, frameon=False, fontsize=legend_fontsize,
        handlelength=3.4, handleheight=2.6, columnspacing=2.0,
    )
    fig.tight_layout(rect=(0, 0.12, 1, 1))

    out_path = _output_dir(uniform_ordering) / (
        charger_type + "_" + venue + "_sunburst_matplotlib_wider_inner.jpeg"
    )
    fig.savefig(str(out_path), format="jpeg", dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out_path


def plot_all_venues(charger_type, venues, venue_behavior_types_dfs,
                    uniform_ordering=UNIFORM_ORDERING):
    """Render and save the 3x3 combined plot for L2 or DC."""
    # Load every venue's data up front so we can compute the (cleaned-data)
    # venue percentages used in the subplot titles.
    venue_dfs = []
    venue_lens = []
    for venue, behavior_types in zip(venues, venue_behavior_types_dfs):
        venue_dfs.append(_load_or_build_sunplot_df(charger_type, venue, behavior_types))
        cleaned_path = VENUE_DATA_DIR / (charger_type + "_" + venue + "_cleaned.feather")
        venue_lens.append(len(pd.read_feather(str(cleaned_path))))
    total_len = sum(venue_lens)
    venue_percs = [round(vlen / total_len * 100) for vlen in venue_lens]

    legend_order = (
        LEGEND_BEHAVIOR_TYPES_BY_CHARGER[charger_type] if uniform_ordering else None
    )
    fig, axes = plt.subplots(3, 3, figsize=(28, 31), dpi=200)
    for i, (venue, vdf, perc) in enumerate(zip(venues, venue_dfs, venue_percs)):
        ax = axes[i // 3, i % 3]
        inner_rows, outer_rows = _extract_ring_data(vdf, legend_order=legend_order)
        _draw_nested_pie(ax, inner_rows, outer_rows)
        title = VENUE_TITLE_LABELS.get(venue, venue) + f" ({perc}%)"
        ax.set_title(title, fontsize=VENUE_TITLE_FONT_SIZE, fontweight="bold", pad=-30)

    behavior_handles, behavior_labels, day_handles, day_labels = (
        _legend_handles(charger_type)
    )
    # Two stacked legends below the 3x3 grid: behavior swatches over
    # two rows, then a single weekday/weekend row beneath. Anchored
    # tight to the figure bottom (and pulled inside the bottom margin
    # of subplots_adjust) so the sunplots themselves can claim as much
    # of the canvas as possible.
    fig.legend(
        behavior_handles, behavior_labels,
        loc="lower center", bbox_to_anchor=(0.5, 0.035),
        ncol=_behavior_legend_ncol(len(behavior_handles)),
        frameon=False, fontsize=LEGEND_FONT_SIZE,
        handlelength=3.4, handleheight=2.6, columnspacing=2.0,
    )
    fig.legend(
        day_handles, day_labels,
        loc="lower center", bbox_to_anchor=(0.5, 0.0),
        ncol=2, frameon=False, fontsize=LEGEND_FONT_SIZE,
        handlelength=3.4, handleheight=2.6, columnspacing=2.0,
    )
    # Tighten inter-subplot spacing so each sunplot reads as big as
    # possible inside the figure. tight_layout would reset these, so we
    # set the figure-fraction margins explicitly instead. The bottom
    # margin reserves a strip for the two stacked legends; top, left,
    # and right are pushed to (or past) the canvas edges so the
    # square-aspect pies grow until they hit the bottom strip.
    fig.subplots_adjust(
        left=0.0, right=1.0, top=1.0, bottom=0.075,
        wspace=-0.30, hspace=0.05,
    )

    out_path = _output_dir(uniform_ordering) / (
        charger_type + "_sunburst_plot_all_venues_matplotlib_wider_inner.jpeg"
    )
    fig.savefig(str(out_path), format="jpeg", dpi=200, bbox_inches="tight")
    plt.close(fig)
    return out_path


if __name__ == "__main__":
    l2_path = plot_all_venues(
        "L2", L2_DF_ORDER, L2_VENUE_DFS, uniform_ordering=UNIFORM_ORDERING,
    )
    dc_path = plot_all_venues(
        "DC", DC_DF_ORDER, DC_VENUE_DFS, uniform_ordering=UNIFORM_ORDERING,
    )
    print("Wrote:")
    print(" ", l2_path)
    print(" ", dc_path)

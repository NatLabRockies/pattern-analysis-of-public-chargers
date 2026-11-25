# Script for creating the per-venue and all-venues L2 "complete patterns"
# dataframes with cluster + behavior_type columns attached. These dfs are
# consumed by step_5_sunplot_matplotlib_wider_inner.py as well as by
# ../Figure_2/step_1_create_dfs_for_example_profile_and_transformed_version.py
# and ../Figure_6/step_1_create_dfs_for_example_patterns.py.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%

import sys
from pathlib import Path

import pandas as pd

# Make the sibling constants/utilities modules in Figure_7/ importable
# regardless of the current working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from constants import L2_DF_ORDER
from utilities import _load_behavior_types

# NOTE: step_3_calculate_cluster_behavior_types.py must be run before this script,
# to create the behavior type dfs that are loaded here.
L2_VENUE_DFS = [_load_behavior_types(venue) for venue in L2_DF_ORDER]

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option("display.max_columns", None)

## User Inputs
# random_number_seed, cluster_algorithm, matlab_results_date, and
# profile_data_date are shared by every script in
# step_4_post_processing_and_graphs/ -- edit them once in
# ../current_results_variables.txt and they will propagate everywhere.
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
# Date of the venue_data feather/csv files written by
# step_3_pattern_analysis_using_matlab/step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py.
data_date = profile_data_date
# Output folder name for this script's outputs. Pinned to matlab_results_date
# so all data sources feeding the Figure 7 sunplot script share one date.
results_date = matlab_results_date

CLUSTER = "Cluster"
BEHAVIOR_TYPE = "behavior_type"

# Anchor all paths to this script's directory so the script works regardless
# of the current working directory it is invoked from.
SCRIPT_DIR = Path(__file__).resolve().parent

# Paths into step_3 outputs.
STEP_3_DIR = SCRIPT_DIR.parents[1] / "step_3_pattern_analysis_using_matlab"
VENUE_DATA_DIR = (
    STEP_3_DIR
    / "step_1_prep_profile_data_for_matlab_pattern_analysis"
    / "venue_data"
    / data_date
)
CLUSTER_ALGORITHM_BY_VENUE_DIR = (
    STEP_3_DIR / "step_2_pattern_analysis_using_matlab" / cluster_algorithm / "by_venue"
)

# Outputs are nested under this script's `data/` folder:
#   data/<cluster_algorithm>/by_venue/L2_<venue>/random_<seed>/<results_date>/  (per-venue feathers)
#   data/<cluster_algorithm>/overall_data/random_<seed>/<results_date>/         (all-venue combined + per-behavior)
OUTPUT_ROOT = SCRIPT_DIR / "data" / cluster_algorithm
OVERALL_DFS_DIR = (
    OUTPUT_ROOT / "overall_data"
    / ("random_" + str(random_number_seed))
    / results_date
)
OVERALL_DFS_DIR.mkdir(parents=True, exist_ok=True)


def _per_venue_output_dir(venue: str) -> Path:
    path = (
        OUTPUT_ROOT / "by_venue" / ("L2_" + venue)
        / ("random_" + str(random_number_seed))
        / results_date
    )
    path.mkdir(parents=True, exist_ok=True)
    return path


def _build_per_venue_and_overall_dfs(venues, venue_dfs):
    """Build per-venue and combined-overall L2 feathers."""
    overall_df_created = False
    overall_df = None
    for venue, behavior_types in zip(venues, venue_dfs):
        venue_df = pd.read_feather(
            VENUE_DATA_DIR / ("L2_" + venue + "_cleaned.feather")
        )
        cluster_csv_path = (
            CLUSTER_ALGORITHM_BY_VENUE_DIR / ("L2_" + venue)
            / ("random_" + str(random_number_seed))
            / matlab_results_date
            / ("clusters_L2_" + venue + ".csv")
        )
        cluster_df = pd.read_csv(cluster_csv_path, header=None)
        cluster_df.columns = [CLUSTER]
        # adding the cluster number as a column to the overall dataframe
        venue_df[CLUSTER] = cluster_df[CLUSTER].tolist()
        behavior_types_dict = behavior_types.set_index(CLUSTER)[BEHAVIOR_TYPE].to_dict()
        venue_df[BEHAVIOR_TYPE] = venue_df[CLUSTER].replace(behavior_types_dict)
        venue_out_dir = _per_venue_output_dir(venue)
        venue_df.to_feather(
            venue_out_dir / ("L2_" + venue + "_with_cluster_info_complete_patterns_df.feather")
        )
        if not overall_df_created:
            overall_df = venue_df
            overall_df_created = True
        else:
            overall_df = pd.concat([overall_df, venue_df])
    overall_df.to_feather(
        OVERALL_DFS_DIR
        / ("L2_overall_complete_pattern_df_with_cluster_info_all_venues.feather")
    )
    for behavior_type in overall_df[BEHAVIOR_TYPE].unique():
        behavior_type_df = overall_df[overall_df[BEHAVIOR_TYPE] == behavior_type]
        behavior_type_df.to_feather(
            OVERALL_DFS_DIR
            / ("L2_" + behavior_type + "_complete_pattern_df_with_cluster_info_all_venues.feather")
        )
    return overall_df


if __name__ == "__main__":
    _build_per_venue_and_overall_dfs(L2_DF_ORDER, L2_VENUE_DFS)
    print(f"Wrote per-venue and overall feathers under {OUTPUT_ROOT}/")

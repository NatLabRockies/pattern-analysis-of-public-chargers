# Script for creating example patterns for each behavior type
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%

import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

# Make `graphs_for_paper_may_2026/` importable as a top-level package when
# this script is run directly (e.g. `python create_dfs_for_example_patterns.py`).
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

## User Inputs
# random_number_seed and matlab_results_date are shared by every plotting
# script in graphs_for_paper_may_2026 -- edit them once in
# current_results_variables.txt and they will propagate everywhere.
_current_results_path = Path(__file__).resolve().parents[2] / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
random_number_seed = int(_current_results["random_number_seed"])
matlab_results_date = _current_results["matlab_results_date"]
profile_data_date = _current_results["profile_data_date"]
# Output folder name for this script's outputs. Pinned to matlab_results_date
# so all data sources feeding the sunplot scripts (weekday/weekend splits,
# detailed-cluster percent-size dfs, example-pattern dfs) share one date and
# can be located by a single date input downstream.
results_date = matlab_results_date

# indexes for specific patterns chosen for each behavior type. Each list
# selects three example pattern rows out of the cluster's pool. The indexes
# below are hand-picked from prior runs; new behavior types added to the L2
# scheme (Always Connected, Extended Early Morning, Early Morning,
# Extended Evening) need their indexes filled in once example patterns have
# been visually inspected. Lines whose indexes are still TBD are commented
# out so the script will run end-to-end on the existing types.
all_day_ind = [0, 1, 2]
evening_ind = [0, 1, 2]
morning_ind = [3,7, 11] #10 might work
overnight_ind = [5, 5000, 50000] # 7 might work
sparse_ind = [0, 1, 2]
always_connected_ind = [0, 1, 5005]
extended_early_morning_ind = [0, 1, 7]
early_morning_ind = [3, 5, 5005]
extended_evening_ind = [3,4, 5000]

CLUSTER = 'Cluster'
BEHAVIOR_TYPE = 'behavior_type'

# Anchor all paths to this script's directory so the script works regardless
# of the current working directory it is invoked from.
SCRIPT_DIR = Path(__file__).resolve().parent

# The combined patterns df is now produced by
# ../Figure_7/step_4_create_pattern_df_with_cluster_info_all_venues.py and lives
# under sunplots/data/k_means/overall_data/random_<seed>/<results_date>/.
SUNPLOTS_OVERALL_DFS_DIR = (
    SCRIPT_DIR / ".." / ".." / "sunplots" / "data" / "k_means" / "overall_data"
    / ("random_" + str(random_number_seed))
    / results_date
).resolve()

# Example-pattern feather/csv outputs continue to live next to this script.
OVERALL_DFS_DIR = (
    SCRIPT_DIR / "data" / "k_means" / "overall_data"
    / ("random_" + str(random_number_seed))
    / results_date
)
OVERALL_DFS_DIR.mkdir(parents=True, exist_ok=True)

overall_df_path = SUNPLOTS_OVERALL_DFS_DIR / "L2_overall_complete_pattern_df_with_cluster_info_all_venues.feather"
if not overall_df_path.exists():
    raise FileNotFoundError(
        f"No combined dataframe was found at {overall_df_path}. Run "
        "../Figure_7/step_4_create_pattern_df_with_cluster_info_all_venues.py "
        "(see sunplots/README.md, step 1) before re-running this script."
    )
overall_df = pd.read_feather(overall_df_path)

#%%

def create_example_df(behavior_type: str, indexes_to_choose: list[int], overall_df = overall_df, venue = "", output_dir = OVERALL_DFS_DIR):
    behavior_type_df = overall_df[overall_df[BEHAVIOR_TYPE] == behavior_type].reset_index(drop=True)
    behavior_type_df = behavior_type_df.loc[indexes_to_choose]
    metadata = ["station_id", "start_date", "first_time", "last_time", "port_no", "Cluster", "behavior_type"]
    behavior_type_df = behavior_type_df.drop(columns=[c for c in metadata if c in behavior_type_df.columns])
    behavior_type_df = behavior_type_df.transpose()
    behavior_type_df.columns = ["Example 1", "Example 2", "Example 3"]
    behavior_type_df = behavior_type_df.stack().reset_index()
    behavior_type_df.columns = ["Time", "Pattern", "Behavior"]
    output_dir = Path(output_dir)
    if venue == "":
        behavior_type_df.to_feather(output_dir / (behavior_type + "_example_patterns.feather"))
        behavior_type_df.to_csv(output_dir / (behavior_type + "_example_patterns.csv"), index = False)
    else:
        behavior_type_df.to_csv(output_dir / (venue + "_" + behavior_type + "_example_patterns.csv"), index = False)

create_example_df("All Day", all_day_ind)
create_example_df("Evening", evening_ind)
create_example_df("Morning", morning_ind)
create_example_df("Overnight", overnight_ind)
create_example_df("Sparse", sparse_ind)
create_example_df("Always Connected", always_connected_ind)
create_example_df("Extended Early Morning", extended_early_morning_ind)
create_example_df("Early Morning", early_morning_ind)
create_example_df("Extended Evening", extended_evening_ind)



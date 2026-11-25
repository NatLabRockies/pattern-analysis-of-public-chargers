# Script for creating the dataframes used to plot Figure 2: six hand-picked
# example L2 daily profiles (long format) and their Walsh-Hadamard-transformed
# versions. Profiles are pulled from the all-venues dataframe written by
# ../Figure_7/step_4_create_pattern_df_with_cluster_info_all_venues.py, and the
# outputs are written to data/<today>/ for
# step_2_plot_example_profile_and_transformed_version.R.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import pandas as pd
import datetime as dt
import os
from pathlib import Path
from sympy import fwht

SCRIPT_DIR = Path(__file__).resolve().parent

# viewing all output rows in pandas
pd.set_option("display.max_rows", None)
pd.set_option('display.max_columns', None)

# get today's date from datetime
DATE = dt.datetime.today().strftime("%m_%d_%Y")

DATA_DIR = os.path.join(SCRIPT_DIR, "data", DATE)
if not os.path.exists(DATA_DIR):
    os.makedirs(DATA_DIR)

## User Inputs
# random_number_seed, matlab_results_date, and profile_data_date are shared
# by every script in step_4_post_processing_and_graphs/ -- edit them once in
# ../current_results_variables.txt and they will propagate everywhere.
_current_results_path = SCRIPT_DIR.parent / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
random_number_seed = int(_current_results["random_number_seed"])
matlab_results_date = _current_results["matlab_results_date"]
profile_data_date = _current_results["profile_data_date"]
# Output folder name for this script's outputs. Pinned to matlab_results_date
# so all data sources share one date and can be located by a single date
# input downstream.
results_date = matlab_results_date
data_date = profile_data_date

# Six indexes hand-picked from the L2 overall pattern dataframe. Edit these
# to swap out the specific example profiles shown in the 2x3 grid.
INDS = [243, 500, 1000, 2000, 10000, 100113]

CLUSTER = 'Cluster'
BEHAVIOR_TYPE = 'behavior_type'
# L2_overall_complete_pattern_df_with_cluster_info_all_venues.feather is
# written by ../Figure_7/step_4_create_pattern_df_with_cluster_info_all_venues.py
# under Figure_7/data/overall_data/random_<seed>/<results_date>/.
OVERALL_DFS_DIR = (
    SCRIPT_DIR.parent / "Figure_7" / "data" / "overall_data"
    / ("random_" + str(random_number_seed))
    / results_date
)

overall_df_path = OVERALL_DFS_DIR / "L2_overall_complete_pattern_df_with_cluster_info_all_venues.feather"
if not overall_df_path.exists():
    raise FileNotFoundError(
        f"No combined dataframe was found at {overall_df_path}. Run "
        "../Figure_7/step_4_create_pattern_df_with_cluster_info_all_venues.py "
        "before re-running this script."
    )
overall_df = pd.read_feather(overall_df_path)

# Drop metadata columns so only the 5-minute time-of-day samples remain.
metadata_cols = [
    "station_id", "start_date", "first_time", "last_time",
    "port_no", "Cluster", "behavior_type",
]
metadata_cols = [c for c in metadata_cols if c in overall_df.columns]
profiles_df = overall_df.drop(columns=metadata_cols)

# Pick the six example rows and reshape into long format
# (Time, Pattern, Behavior) for easy faceting in ggplot.
selected = profiles_df.iloc[INDS].reset_index(drop=True)
pattern_labels = [f"Example {i + 1}" for i in range(len(INDS))]
selected.index = pattern_labels
long_df = (
    selected
    .transpose()
    .reset_index()
    .rename(columns={"index": "Time"})
    .melt(id_vars="Time", var_name="Pattern", value_name="Behavior")
)
long_df["Time"] = long_df["Time"].astype(float)
long_df["Behavior"] = long_df["Behavior"].astype(float)
# Preserve pattern ordering (Example 1..6) rather than alphabetical.
long_df["Pattern"] = pd.Categorical(
    long_df["Pattern"], categories=pattern_labels, ordered=True
)
long_df = long_df.sort_values(["Pattern", "Time"]).reset_index(drop=True)
long_df.to_feather(DATA_DIR + "/" + "example_patterns.feather")
long_df.to_csv(DATA_DIR + "/" + "example_patterns.csv", index=False)

# Walsh-Hadamard-transform each selected profile individually, then reshape
# the results into the same long format as above. fwht zero-pads inputs up
# to the next power of 2 (288 -> 512 samples), so use a positional index
# for the transformed series rather than the original time-of-day labels.
transformed_cols = {}
for label, row in zip(pattern_labels, selected.itertuples(index=False)):
    transformed_cols[label] = [float(v) for v in fwht(list(row))]
transformed_length = len(next(iter(transformed_cols.values())))
transformed_df = pd.DataFrame(transformed_cols, index=range(transformed_length))
transformed_long = (
    transformed_df
    .reset_index()
    .rename(columns={"index": "Time"})
    .melt(id_vars="Time", var_name="Pattern", value_name="transformed_behavior")
)
transformed_long["Time"] = transformed_long["Time"].astype(float)
transformed_long["transformed_behavior"] = transformed_long["transformed_behavior"].astype(float)
transformed_long["Pattern"] = pd.Categorical(
    transformed_long["Pattern"], categories=pattern_labels, ordered=True
)
transformed_long = transformed_long.sort_values(["Pattern", "Time"]).reset_index(drop=True)
transformed_long.to_feather(DATA_DIR + "/" + "example_patterns_transformed.feather")
transformed_long.to_csv(DATA_DIR + "/" + "example_patterns_transformed.csv", index=False)

# %%

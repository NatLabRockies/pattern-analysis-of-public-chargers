# Script to calculate the percent of daily profiles in each cluster that occur on
# a weekday vs. a weekend, for each L2 venue. Clusters come from the MATLAB
# results in step_3_pattern_analysis_using_matlab/step_2_pattern_analysis_using_matlab/,
# and the per-cluster percentages are saved to
# data/L2_<venue>/random_<seed>/<matlab_results_date>/.
# Needs to be run before step_5_sunplot_matplotlib_wider_inner.py when
# generating sunplots with new data.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import os
from datetime import date
from pathlib import Path

import pandas as pd
import numpy as np

## User Inputs
# L2 venues to run the script for
L2_venues = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
# random_number_seed, matlab_results_date, and profile_data_date are shared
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
profile_data_date = _current_results["profile_data_date"]
# Date of the venue_data feather/csv files written by
# step_3_pattern_analysis_using_matlab/step_1_prep_profile_data_for_matlab_pattern_analysis/step_2_clean_and_create_data_for_matlab.py.
data_date = profile_data_date
# Output folder name for this script's outputs. Pinned to matlab_results_date
# so all data sources feeding the Figure 7 sunplot script (weekday/weekend splits,
# detailed-cluster percent-size dfs, example-pattern dfs) share one date and
# can be located by a single date input downstream.
results_date = matlab_results_date

# constants
CLUSTER = 'cluster'
DAY_TYPE_COLUMN = "day_type"
WEEKDAY = "Weekday"
WEEKEND = "Weekend"

# Paths into step_3 outputs.
SCRIPT_DIR = Path(__file__).resolve().parent
STEP_3_DIR = SCRIPT_DIR.parents[1] / "step_3_pattern_analysis_using_matlab"
VENUE_DATA_DIR = str(
    STEP_3_DIR / "step_1_prep_profile_data_for_matlab_pattern_analysis" / "venue_data" / data_date
)
MATLAB_RESULTS_DIR = str(
    STEP_3_DIR / "step_2_pattern_analysis_using_matlab"
)

# Output mirrors the MATLAB output structure, nested under a top-level `data/`
# folder in this script's directory:
#   data/L2_<venue>/random_<seed>/<results_date>/
OUTPUT_ROOT = str(SCRIPT_DIR / "data")


def _per_venue_output_dir(venue: str) -> str:
    path = (
        OUTPUT_ROOT + "/L2_" + venue
        + "/random_" + str(random_number_seed)
        + "/" + results_date
    )
    if not os.path.exists(Path(path)):
        os.makedirs(Path(path))
    return path


def _matlab_results_dir(venue: str) -> str:
    return (
        MATLAB_RESULTS_DIR + "/L2_" + venue
        + "/random_" + str(random_number_seed)
        + "/" + matlab_results_date
    )


def weekday_or_weekend(day_of_week):
    if day_of_week > 4:
        return WEEKEND
    else:
        return WEEKDAY

def calculate_weekday_weekend_splits(venue):
    """Calculates percent of patterns that are weekday vs. weekend for each cluster within a venue type, and saves
    csv and feather files with this info to be used for plotting."""
    output_dir = _per_venue_output_dir(venue)
    matlab_dir = _matlab_results_dir(venue)

    overall_venue_df = pd.read_feather(
        VENUE_DATA_DIR + "/L2_" + venue + "_cleaned.feather"
    )

    cluster_df = pd.read_csv(
        matlab_dir + "/clusters_L2_" + venue + ".csv", header=None
    )

    cluster_df.columns = [CLUSTER]

    #checking to make sure the station/date by row dataframe for given venue and the dataframe matching index to cluster number for given venue are the same length
    print(venue, "overall venue df length:", len(overall_venue_df))
    print(venue, "cluster df length:", len(cluster_df))
    
    assert(len(overall_venue_df) == len(cluster_df))

    #adding the cluster number as a column to the overall dataframe
    overall_venue_df[CLUSTER] = cluster_df[CLUSTER].tolist()

    # adding column that specifies whether a given daily pattern happened on a weekday or weekend
    overall_venue_df["day_of_week"] = pd.to_datetime(overall_venue_df['start_date']).dt.dayofweek
    overall_venue_df[DAY_TYPE_COLUMN] = overall_venue_df["day_of_week"].apply(weekday_or_weekend)

    weekday_or_weekend_df = pd.DataFrame(columns = ['Cluster', 'day_type', 'Percent'])

    #iterating through all clusters in the data
    for cluster in np.sort(overall_venue_df[CLUSTER].unique()):
        one_cluster_only_df: pd.DataFrame = overall_venue_df[overall_venue_df[CLUSTER] == cluster]
        cluster_df_length = len(one_cluster_only_df)
        print(venue, cluster, "cluster df length:", cluster_df_length)
        weekday_df = one_cluster_only_df[one_cluster_only_df[DAY_TYPE_COLUMN] == WEEKDAY]
        weekday_df_length = len(weekday_df)
        print(venue, cluster, "weekday df length:", weekday_df_length)
        weekend_df = one_cluster_only_df[one_cluster_only_df[DAY_TYPE_COLUMN] == WEEKEND]
        weekend_df_length = len(weekend_df)
        print(venue, cluster, "weekend df length:", weekend_df_length)
        percent_weekday = (weekday_df_length/cluster_df_length) * 100
        percent_weekend = (weekend_df_length/cluster_df_length) * 100
        weekday_or_weekend_df.loc[len(weekday_or_weekend_df)] = [cluster, WEEKDAY, percent_weekday]
        weekday_or_weekend_df.loc[len(weekday_or_weekend_df)] = [cluster, WEEKEND, percent_weekend]

    weekday_or_weekend_df.to_csv(
        output_dir + "/day_type_percentages_L2_" + venue + ".csv", index=False
    )
    weekday_or_weekend_df.to_feather(
        output_dir + "/day_type_percentages_L2_" + venue + ".feather"
    )



if __name__ == "__main__":
    for venue in L2_venues:
        calculate_weekday_weekend_splits(venue)

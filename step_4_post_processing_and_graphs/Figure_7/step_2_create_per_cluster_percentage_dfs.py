# Script to create, for each L2 venue, the per-cluster dataframes used for the
# the Figure 7 sunplots: the percentage of profiles
# that are 0 (not occupied), 1 (charging), and 2 (connected not charging) at
# each 5-minute time, the cleaned cluster centers, cluster sizes, and the
# percent size of each cluster. Clusters come from the MATLAB results in
# step_3_pattern_analysis_using_matlab/step_2_pattern_analysis_using_matlab/,
# and outputs are saved to
# data/L2_<venue>/random_<seed>/<matlab_results_date>/.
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
TIMES_NUM = [float(number) for number in list(range(0, 1440, 5))]
TIMES = [str(time) for time in TIMES_NUM]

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


def _get_output_dir(venue: str) -> str:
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


def create_detailed_cluster_plots_dfs(venue):
    output_dir = _get_output_dir(venue)
    matlab_dir = _matlab_results_dir(venue)

    overall_venue_df = pd.read_feather(
        VENUE_DATA_DIR + "/L2_" + venue + "_cleaned.feather"
    )

    overall_length = len(overall_venue_df)

    percent_size_df = pd.DataFrame()

    cluster_df = pd.read_csv(
        matlab_dir + "/clusters_L2_" + venue + ".csv", header=None
    )

    cluster_df.columns = [CLUSTER]
    cluster_centers_df = pd.read_csv(
        matlab_dir + "/inverse_L2_" + venue + ".csv", header=None
    )

    # naming the columns based on cluster number
    cluster_centers_df.columns = [str(column) for column in range(1,cluster_df[CLUSTER].max()+1)]

    # ensuring that the clusters are only the actual data, and not any extra padded data resulting from the transform
    cluster_centers_df = cluster_centers_df.head(288)

    # adding time column
    cluster_centers_df["Time"] = TIMES_NUM


    #checking to make sure the station/date by row dataframe for given venue and the dataframe matching index to cluster number for given venue are the same length
    print(venue, "overall venue df length:", len(overall_venue_df))
    print(venue, "cluster df length:", len(cluster_df))
    
    assert(len(overall_venue_df) == len(cluster_df))

    #adding the cluster number as a column to the overall dataframe
    overall_venue_df[CLUSTER] = cluster_df[CLUSTER].tolist()

    overall_0_df = pd.DataFrame()
    overall_0_df["Time"] = TIMES_NUM
    overall_1_df = pd.DataFrame()
    overall_1_df["Time"] = TIMES_NUM
    overall_2_df = pd.DataFrame()
    overall_2_df["Time"] = TIMES_NUM

    cluster_sizes_path = output_dir + "/L2_" + venue + "_cluster_sizes.txt"
    with open(cluster_sizes_path, 'w') as file:
        file.write("")

    #iterating through all clusters in the data
    for cluster in np.sort(overall_venue_df[CLUSTER].unique()):
        # getting a df that only contains the venue of datapoints in a single cluster
        venue_cluster_df = pd.DataFrame()
        venue_cluster_df["Time"] = TIMES_NUM
        one_cluster_only_df: pd.DataFrame = overall_venue_df[overall_venue_df[CLUSTER] == cluster]
        one_cluster_only_df_len = len(one_cluster_only_df)
        # recording the size of each cluster
        with open(cluster_sizes_path, 'a') as file:
            file.write('cluster ' + str(cluster) + ": " + str(len(one_cluster_only_df)) + "\n")
        percent_size = round((len(one_cluster_only_df) / overall_length) * 100)
        percent_size_df[str(cluster)] = [percent_size]
        cluster_column_name = str(cluster) + " (" + str(percent_size) + "%)"
        cluster_centers_df = cluster_centers_df.rename(columns = {str(cluster): cluster_column_name})
        # grouping by unique element in each time column, and counting the size of each group (so, the resulting list is a list of pandas series 
        # containing the number of 0,1,2 for each time)
        counts_by_time = [one_cluster_only_df.groupby(time).size() for time in TIMES]
        # if the count for 0,1 or 2 does not exist for a given series, adding the count for the missing number as "0" (since this means there were none of this number
        # for this specific time and venue and cluster)
        for i in range(len(counts_by_time)):
            count_for_specific_time = counts_by_time[i]
            for number in [0,1,2]:
                if number not in count_for_specific_time.index:
                    count_for_specific_time[number] = 0
            counts_by_time[i] = count_for_specific_time
        # creating lists with the percentage of 0,1 and 2s for each time
        counts_for_0_by_time = [((count_by_time[0] / one_cluster_only_df_len) * 100) for count_by_time in counts_by_time]
        counts_for_1_by_time = [((count_by_time[1] / one_cluster_only_df_len) * 100) for count_by_time in counts_by_time]
        counts_for_2_by_time = [((count_by_time[2] / one_cluster_only_df_len) * 100) for count_by_time in counts_by_time]
        counts_for_2_greater_than_0 = [count for count in counts_for_2_by_time if count > 0]
        print("percent connected not charging (when greater than 0):", "L2", venue, cluster, counts_for_2_greater_than_0)
        venue_cluster_df["zero"] = counts_for_0_by_time
        venue_cluster_df["one"] = counts_for_1_by_time
        venue_cluster_df["two"] = counts_for_2_by_time
        venue_cluster_df.to_feather(
            output_dir + "/percentage_0_1_2_for_cluster_" + str(cluster)
            + "_L2_" + venue + ".feather"
        )
        overall_0_df[cluster_column_name] = counts_for_0_by_time
        overall_1_df[cluster_column_name] = counts_for_1_by_time
        overall_2_df[cluster_column_name] = counts_for_2_by_time

    # saving clusters data
    cluster_centers_df.to_feather(
        output_dir + "/cleaned_cluster_centers_df_L2_" + venue + ".feather"
    )

    overall_0_df.to_feather(
        output_dir + "/percentage_of_0s_by_cluster_L2_" + venue + ".feather"
    )
    overall_1_df.to_feather(
        output_dir + "/percentage_of_1s_by_cluster_L2_" + venue + ".feather"
    )
    overall_2_df.to_feather(
        output_dir + "/percentage_of_2s_by_cluster_L2_" + venue + ".feather"
    )
    percent_size_df.to_feather(
        output_dir + "/percent_size_of_clusters_L2_" + venue + ".feather"
    )

if __name__ == "__main__":
    for venue in L2_venues:
        create_detailed_cluster_plots_dfs(venue)

# %%

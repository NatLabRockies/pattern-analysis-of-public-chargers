# script to create dfs with percentage of 0,1,2 for L2/DC and each venue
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
# L2 and DC venues to run the script for
# L2_venues = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
L2_venues = []
# DC_venues = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']
DC_venues = []
# If True, also build the per-cluster dataframes for the overall DC
# (2022-2023) pattern analysis produced by pattern_analysis_k_means_default.m
# when its run_overall_dc_analysis flag is true.
include_overall_dc_analysis = True
# If True, also build the per-cluster dataframes for the DC power level
# (2022-2023) pattern analysis produced by pattern_analysis_k_means_default.m
# when its run_dc_power_level_analysis flag is true.
include_dc_power_level_analysis = True
DC_power_levels = ['20_50', '50_100', '100_250', '250_plus']
# random_number_seed, cluster_algorithm, and matlab_results_date are shared by every plotting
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
# Date of the venue_data feather/csv files written by
# step_3 / step_1_prep_profile_data_for_matlab_pattern_analysis.
data_date = profile_data_date
# Output folder name for this script's outputs. Pinned to matlab_results_date
# so all data sources feeding the sunplot scripts (weekday/weekend splits,
# detailed-cluster percent-size dfs, example-pattern dfs) share one date and
# can be located by a single date input downstream.
results_date = matlab_results_date

# constants
CLUSTER = 'cluster'
TIMES_NUM = [float(number) for number in list(range(0, 1440, 5))]
TIMES = [str(time) for time in TIMES_NUM]
L2 = 'L2'
DC = 'DC'

# Paths into step_3 outputs (relative to this script's directory).
STEP_3_RESULTS_ROOT = "../../../step_3_pattern_analysis_using_matlab/pattern_analysis_results"
VENUE_DATA_DIR = STEP_3_RESULTS_ROOT + "/step_1_prep_profile_data_for_matlab_pattern_analysis/venue_data/" + data_date
OVERALL_DATA_DIR = STEP_3_RESULTS_ROOT + "/step_1_prep_profile_data_for_matlab_pattern_analysis/overall_data/" + data_date
POWER_LEVEL_DATA_DIR = STEP_3_RESULTS_ROOT + "/step_1_prep_profile_data_for_matlab_pattern_analysis/power_level_data/" + data_date
CLUSTERING_BY_VENUE_DIR = STEP_3_RESULTS_ROOT + "/step_2_pattern_analysis_using_matlab/" + cluster_algorithm + "/by_venue"
CLUSTERING_OVERALL_DC_DIR = STEP_3_RESULTS_ROOT + "/step_2_pattern_analysis_using_matlab/" + cluster_algorithm + "/overall_DC"
CLUSTERING_DC_POWER_LEVEL_DIR = STEP_3_RESULTS_ROOT + "/step_2_pattern_analysis_using_matlab/" + cluster_algorithm + "/by_dc_power_level"
# Venue label used by pattern_analysis_k_means_default.m for the overall
# DC (2022-2023) run. Filenames produced by MATLAB use this string.
OVERALL_DC_VENUE = "overall_2020_2023"

# Output mirrors the MATLAB output structure, nested under a top-level `data/`
# folder in this script's directory:
#   data/<cluster_algorithm>/by_venue/<L2|DC>_<venue>/random_<seed>/<results_date>/
#   data/<cluster_algorithm>/overall_DC/random_<seed>/<results_date>/
#   data/<cluster_algorithm>/by_dc_power_level/<power_level>/random_<seed>/<results_date>/
OUTPUT_ROOT = "data/" + cluster_algorithm


def _get_output_dir(l2_or_dc: str, subset: str, overall_dc: bool = False, dc_power_level: bool = False) -> str:
    if overall_dc:
        path = (
            OUTPUT_ROOT + "/overall_DC"
            + "/random_" + str(random_number_seed)
            + "/" + results_date
        )
    elif dc_power_level:
        path = (
            OUTPUT_ROOT + "/by_dc_power_level/DC_" + subset
            + "/random_" + str(random_number_seed)
            + "/" + results_date
        )
    else:
        path = (
            OUTPUT_ROOT + "/by_venue/" + l2_or_dc + "_" + subset
            + "/random_" + str(random_number_seed)
            + "/" + results_date
        )
    if not os.path.exists(Path(path)):
        os.makedirs(Path(path))
    return path


def _matlab_results_dir(l2_or_dc: str, subset: str, overall_dc: bool = False, dc_power_level: bool = False) -> str:
    if overall_dc:
        return (
            CLUSTERING_OVERALL_DC_DIR
            + "/random_" + str(random_number_seed)
            + "/" + matlab_results_date
        )
    elif dc_power_level:
        return (
            CLUSTERING_DC_POWER_LEVEL_DIR + "/DC_" + subset
            + "/random_" + str(random_number_seed)
            + "/" + matlab_results_date
        )
    return (
        CLUSTERING_BY_VENUE_DIR + "/" + l2_or_dc + "_" + subset
        + "/random_" + str(random_number_seed)
        + "/" + matlab_results_date
    )


def create_detailed_cluster_plots_dfs(l2_or_dc, subset, random_number_seed, results_date, data_date, overall_dc=False, dc_power_level=False):
    output_dir = _get_output_dir(l2_or_dc, subset, overall_dc=overall_dc, dc_power_level=dc_power_level)
    matlab_dir = _matlab_results_dir(l2_or_dc, subset, overall_dc=overall_dc, dc_power_level=dc_power_level)

    if overall_dc:
        overall_venue_df = pd.read_feather(
            OVERALL_DATA_DIR + "/DC_cleaned_2020_2023.feather"
        )
    elif dc_power_level:
        overall_venue_df = pd.read_feather(
            POWER_LEVEL_DATA_DIR + "/DC_2020_2023_" + subset + "_cleaned.feather"
        )
    else:
        overall_venue_df = pd.read_feather(
            VENUE_DATA_DIR + "/" + l2_or_dc + "_" + subset + "_cleaned.feather"
        )

    overall_length = len(overall_venue_df)

    percent_size_df = pd.DataFrame()

    cluster_df = pd.read_csv(
        matlab_dir + "/clusters_" + l2_or_dc + "_" + subset + ".csv", header=None
    )

    cluster_df.columns = [CLUSTER]
    cluster_centers_df = pd.read_csv(
        matlab_dir + "/inverse_" + l2_or_dc + "_" + subset + ".csv", header=None
    )

    # naming the columns based on cluster number
    cluster_centers_df.columns = [str(column) for column in range(1,cluster_df[CLUSTER].max()+1)]

    # ensuring that the clusters are only the actual data, and not any extra padded data resulting from the transform
    cluster_centers_df = cluster_centers_df.head(288)

    # adding time column
    cluster_centers_df["Time"] = TIMES_NUM


    #checking to make sure the station/date by row dataframe for given venue and the dataframe matching index to cluster number for given venue are the same length
    print(l2_or_dc, subset, "overall subset df length:", len(overall_venue_df))
    print(l2_or_dc, subset, "cluster df length:", len(cluster_df))
    
    assert(len(overall_venue_df) == len(cluster_df))

    #adding the cluster number as a column to the overall dataframe
    overall_venue_df[CLUSTER] = cluster_df[CLUSTER].tolist()

    overall_0_df = pd.DataFrame()
    overall_0_df["Time"] = TIMES_NUM
    overall_1_df = pd.DataFrame()
    overall_1_df["Time"] = TIMES_NUM
    overall_2_df = pd.DataFrame()
    overall_2_df["Time"] = TIMES_NUM

    cluster_sizes_path = output_dir + "/" + l2_or_dc + "_" + subset + "_cluster_sizes.txt"
    with open(cluster_sizes_path, 'w') as file:
        file.write("")

    #iterating through all clusters in the data
    for cluster in np.sort(overall_venue_df[CLUSTER].unique()):
        # getting a df that only contains the subset of datapoints in a single cluster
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
        print("percent connected not charging (when greater than 0):", l2_or_dc, subset, cluster, counts_for_2_greater_than_0)
        venue_cluster_df["zero"] = counts_for_0_by_time
        venue_cluster_df["one"] = counts_for_1_by_time
        venue_cluster_df["two"] = counts_for_2_by_time
        venue_cluster_df.to_feather(
            output_dir + "/percentage_0_1_2_for_cluster_" + str(cluster)
            + "_" + l2_or_dc + "_" + subset + ".feather"
        )
        overall_0_df[cluster_column_name] = counts_for_0_by_time
        overall_1_df[cluster_column_name] = counts_for_1_by_time
        overall_2_df[cluster_column_name] = counts_for_2_by_time

    # saving clusters data
    cluster_centers_df.to_feather(
        output_dir + "/cleaned_cluster_centers_df_" + l2_or_dc + "_" + subset + ".feather"
    )

    overall_0_df.to_feather(
        output_dir + "/percentage_of_0s_by_cluster_" + l2_or_dc + "_" + subset + ".feather"
    )
    overall_1_df.to_feather(
        output_dir + "/percentage_of_1s_by_cluster_" + l2_or_dc + "_" + subset + ".feather"
    )
    overall_2_df.to_feather(
        output_dir + "/percentage_of_2s_by_cluster_" + l2_or_dc + "_" + subset + ".feather"
    )
    percent_size_df.to_feather(
        output_dir + "/percent_size_of_clusters_" + l2_or_dc + "_" + subset + ".feather"
    )

if __name__ == "__main__":
    for venue in L2_venues:
        create_detailed_cluster_plots_dfs(L2, venue, random_number_seed, results_date, data_date)
    for venue in DC_venues:
        create_detailed_cluster_plots_dfs(DC, venue, random_number_seed, results_date, data_date)
    if include_overall_dc_analysis:
        create_detailed_cluster_plots_dfs(
            DC, OVERALL_DC_VENUE, random_number_seed, results_date, data_date,
            overall_dc=True,
        )
    if include_dc_power_level_analysis:
        for power_level in DC_power_levels:
            create_detailed_cluster_plots_dfs(
                DC, power_level, random_number_seed, results_date, data_date,
                dc_power_level=True,
            )

# %%

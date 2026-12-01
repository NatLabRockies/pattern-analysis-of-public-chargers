# Pattern Analysis of Public Charging Sessions

This repository contains the analysis code for the paper **"Nine Daily Behaviors of Public Level 2 Charging Stations Across Venue Types: A Clustering Analysis of Station-Day Profiles."**

The code turns charging session data from public Level 2 (L2) stations (EV WATTS and AFDC) into daily station profiles and groups them by venue type with k-means clustering on Walsh-Hadamard-transformed profiles. Each cluster is then classified into a daily behavior type, and the scripts produce the figures used in the paper.

> **Data Notes:** The charging session data (EV WATTS and AFDC sessions, including the EV WATTS `port.csv` files) are not public and are not included in this repository. The code is provided here for the purpose of transparency but without session data is not runnable. The publicly available external data used by Figure 4 are listed under [External public data](#external-public-data). The session data used in this analysis is assumed to be already partially cleaned. For earlier cleaning steps, see the analysis code used for the paper "Time matters: A survival analysis of public electric vehicle charging infrastructure utilization", which uses the same underlying sessions data with the same initial cleaning process, and can be accessed here: https://doi.org/10.5281/zenodo.20693685.

## External public data

These files are not included in the repository but can be downloaded. Place them at the paths shown, relative to the repository root.

| Data | Used by | Expected path |
| --- | --- | --- |
| AFDC Station Locator, historical single day (Dec 31, 2025) | Figure 4, panel B (L2 station counts by state) | `source_data/afdc_station_locator/alt_fuel_stations_historical_day (Dec 31 2025).csv` |
| US Census 2018 cartographic boundary file, states (1:500k) | Figure 4 (state map) | `source_data/geographic_map/cb_2018_us_state_500k/` |

- **AFDC Station Locator:** go to the Alternative Fuels Data Center [Data Downloads](https://afdc.energy.gov/data_download) page and choose the Alternative Fueling Station Locator dataset. Set Timeframe to **Past**, Historical Type to **Single day**, Date to **December 31, 2025**, Fuel Type to **Electric**, Station Access to **Public**, Station Status to **Available** and Country to **United States**. Save the CSV under the file name shown above. The script keeps only stations with at least one Level 2 EVSE (`EV Level2 EVSE Num`) in the 50 states and DC.
- **Census state boundaries:** download [`cb_2018_us_state_500k.zip`](https://www2.census.gov/geo/tiger/GENZ2018/shp/cb_2018_us_state_500k.zip) from the US Census Bureau [2018 Cartographic Boundary Files](https://www.census.gov/geographies/mapping-files/2018/geo/carto-boundary-file.html) page, then unzip it into the folder shown above.

## Workflow

Run the steps in order. Each script reads the outputs of the earlier steps from date-stamped folders (`MM_DD_YYYY`) and writes its own outputs to a folder stamped with today's date. Update the input-date constants near the top of each script so they point at the run you want to use.

1. **`step_1_additional_session_data_cleaning/`** cleans the combined EVW/AFDC L2 sessions further. It validates port/station IDs, attaches EVW port counts, and normalizes location fields.
2. **`step_2_daily_profile_creation/`**
   1. `step_1_process_data_for_pattern_analysis.py` filters sessions to 2019–2023 and splits sessions that cross midnight into daily sessions.
   2. `step_2_create_pattern_analysis_df.py` packs sessions into ports and builds a 288-bin (5-minute) profile for each port-day. In each bin, `0` = not occupied, `1` = charging and `2` = connected not charging.
3. **`step_3_pattern_analysis_using_matlab/`**
   1. `step_1_prep_profile_data_for_matlab_pattern_analysis/` builds a station → venue lookup and splits the profiles by venue into MATLAB-ready CSVs.
   2. `step_2_pattern_analysis_using_matlab/pattern_analysis_k_means.m` applies the Walsh-Hadamard transform and runs k-means clustering for each venue. It picks the number of clusters with the elbow method and removes singleton clusters. Run it from its own directory.
4. **`step_4_post_processing_and_graphs/`** post-processes the clustering results and creates the paper figures, with one folder per figure:
   - **Figure 7** (`step_1` through `step_5`) attaches clusters to profiles, classifies each cluster into one of nine behavior types, and draws the 3x3 grid of per-venue sunburst plots. Run Figure 7 before Figures 2, 5, 6, 8 and 9, which use its outputs.
   - **Figure 4** `step_1` produces the yearly and state counts used by Figures 3 and 4.
   - All other figure scripts can then be run, with some have a step 1 and a step 2 script which must be run in order.

   The shared settings `random_number_seed`, `matlab_results_date` and `profile_data_date` are set once in `step_4_post_processing_and_graphs/current_results_variables.txt`. Every step 4 script reads them from there.

## Requirements

- **Python 3**: pandas, numpy, pyarrow, swifter, sympy, matplotlib, geopandas, shapely, Pillow
- **MATLAB**: Statistics and Machine Learning Toolbox (`kmeans`) and Signal Processing Toolbox (`fwht`/`ifwht`)
- **R**: tidyverse, arrow, feather, ggpubr, gridExtra, viridis, glue, scales, formatR, rstudioapi. The R scripts are meant to be run from RStudio.

## Contact

Robin Steuteville: Robin.Steuteville@nlr.gov

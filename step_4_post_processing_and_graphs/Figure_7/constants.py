# Constants shared by the Figure 7 scripts
# (step_4_create_pattern_df_with_cluster_info_all_venues.py,
# step_5_sunplot_matplotlib_wider_inner.py, and utilities.py): the L2 venue
# order and the random_number_seed / matlab_results_date read from
# ../current_results_variables.txt, defined here so they can be edited in one
# place.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

from pathlib import Path


L2_DF_ORDER = ['Business', 'Fleet', 'Govt', 'Hotel', 'Leisure', 'Med', 'Parking', 'Retail', 'Travel']

# current results variables (shared by every script in
# step_4_post_processing_and_graphs/)
_current_results_path = Path(__file__).resolve().parents[1] / "current_results_variables.txt"
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
RANDOM_NUMBER_SEED = int(_current_results["random_number_seed"])
MATLAB_RESULTS_DATE = _current_results["matlab_results_date"]

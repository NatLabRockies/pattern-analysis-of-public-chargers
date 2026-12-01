# Utility functions shared by the Figure 7 scripts. Provides
# _load_behavior_types, which loads the per-venue cluster -> behavior type
# table written by step_3_categorize_cluster_behavior_types.py for the current
# random_number_seed and matlab_results_date.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

import sys
from pathlib import Path

# Make sibling modules in Figure_7/ importable regardless of the current
# working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from step_3_categorize_cluster_behavior_types import load_cluster_behavior_types
import constants

def _load_behavior_types(venue):
    return load_cluster_behavior_types(
        venue, constants.RANDOM_NUMBER_SEED, constants.MATLAB_RESULTS_DATE
    )

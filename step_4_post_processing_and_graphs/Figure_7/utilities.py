"""
Utility functions shared by the Figure 7 scripts.
"""
import sys
from pathlib import Path

# Make sibling modules in Figure_7/ importable regardless of the current
# working directory.
sys.path.insert(0, str(Path(__file__).resolve().parent))

from step_3_calculate_cluster_behavior_types import load_cluster_behavior_types
import constants

def _load_behavior_types(venue):
    return load_cluster_behavior_types(
        venue, constants.RANDOM_NUMBER_SEED, constants.MATLAB_RESULTS_DATE
    )

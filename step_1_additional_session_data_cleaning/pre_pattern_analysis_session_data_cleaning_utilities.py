# Constants and helper functions used by pre_pattern_analysis_session_data_cleaning.py
# for the additional cleaning of sessions data prior to reorganizing it for
# pattern analysis.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

import os
import datetime as dt
import pandas as pd

# constants
# column names
ZIP_COLUMN = 'postal_code'
ADDRESS_ZIP = 'address_zip'
LAT_LON = 'lat_lon'
PORT_ID = 'port_id'
ID = 'id'
STATION_ID = 'station_id'
CONNECTED_MINS = 'connected_mins'
DATABASE_COLUMN = 'database'
EVW_PORT_COUNT_FROM_CSV = 'evw_port_count_from_csv'
LAT_COLUMN = 'lat'
LON_COLUMN = 'lon'
ADDRESS_COLUMN = 'address'
OLD_STATION_ID_COLUMN = 'old_station_id'

# numbers
LAT_LON_DECIMAL_PLACES = 4

# date
DATE = dt.datetime.now().strftime("%m_%d_%Y")

# directories (relative to the step_1_additional_session_data_cleaning folder)
MID_DATA_CREATION_DIR = os.path.join("mid_creation_data", DATE)

# databases
EVW = 'EVW'
AFDC = 'AFDC'


def add_zero(zip):
    """
    adding zeroes to the front of any station_zip that has length four

    # Arguments:
    - `zip`: zip code to check/add zero to if needed
    """
    if pd.notna(zip):
        if len(zip) == 4:
            zip = '0' + zip
    return zip


def add_evw(id):
    """
    Adds 'EVW' to front of provided string and returns updated string

    # Arguments:
    - `id`: id to add 'EVW' to
    """
    new_id = 'EVW' + id
    return new_id


def return_lowercase(string: str):
    """
    returns lowercase version of a string, and does not
    return an error if the string is empty (just returns the empty string)

    # Arguments:
    - `string`: string to make lowercase
    """
    if string != "":
        string = string.lower()
    return string


def remove_extra_spaces(string: str):
    """
    returns string without any leading or trailing spaces, and does not
    return an error if the string is empty (just returns the empty string)

    # Arguments:
    - `string`: string to remove leading/trailing spaces from
    """
    if string != "":
        string = string.strip()
    return string


def origin_database(id: str):
    """
    takes a session id, and returns what database it was from, based on
    whether the id starts with "EVW" or "AFDC"

    # Arguments:
    - `id`: session id to check
    """
    if id.startswith(EVW):
        return EVW
    elif id.startswith(AFDC):
        return AFDC
    else:
        raise ValueError("id should either start with EVW or AFDC")


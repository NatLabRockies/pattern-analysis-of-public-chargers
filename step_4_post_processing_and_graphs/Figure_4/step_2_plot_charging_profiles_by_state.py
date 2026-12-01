# Script for creating Figure 4, a pair of US state geographic maps:
#   Panel A - number of L2 charging station daily profiles by state (from the
#             state counts written by step_1_calculate_state_yearly_and_total_counts.py)
#   Panel B - number of AFDC L2 EV charging stations by state (Dec 31 2025)
# Each panel is saved individually, and the two are stacked into one combined
# figure saved as <today>/L2_combined_profiles_and_stations.png.
#
# Author: Robin Steuteville
# Contact: Robin.Steuteville@nlr.gov
# Date: November 2026

#%%
import io
import matplotlib.font_manager as fm
from PIL import Image, ImageDraw, ImageFont
import pandas as pd
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
import matplotlib.colors as mcolors
import geopandas as gpd
from shapely.geometry import Polygon
import os
import datetime as dt
from pathlib import Path
from matplotlib.colors import LogNorm


# Pull profile_data_date from the shared current_results file so this script
# reads the same state-count csv that step_1_calculate_state_yearly_and_total_counts.py
# just produced.
SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
_current_results_path = (SCRIPT_DIR / ".." / "current_results_variables.txt").resolve()
_current_results = {}
for _line in _current_results_path.read_text().splitlines():
    if "=" in _line:
        _k, _v = _line.split("=", 1)
        _current_results[_k.strip()] = _v.strip()
profile_data_date = _current_results["profile_data_date"]

DATE = dt.datetime.today().strftime("%m_%d_%y")
SAVE_DIR = os.path.join(SCRIPT_DIR, DATE)
if not os.path.exists(SAVE_DIR):
    os.makedirs(SAVE_DIR)

# Approach for drawing the US map with Alaska and Hawaii insets is based on:
# https://medium.com/@alex_44314/use-python-geopandas-to-make-a-us-map-with-alaska-and-hawaii-39a9f5c222c6

# updating state names to abbreviations for merging with geographic data
state_abbreviation_map = {
    'Alabama': 'AL', 'Alaska': 'AK', 'Arizona': 'AZ', 'Arkansas': 'AR', 'California': 'CA',
    'Colorado': 'CO', 'Connecticut': 'CT', 'Delaware': 'DE', 'Florida': 'FL', 'Georgia': 'GA',
    'Hawaii': 'HI', 'Idaho': 'ID', 'Illinois': 'IL', 'Indiana': 'IN', 'Iowa': 'IA',
    'Kansas': 'KS', 'Kentucky': 'KY', 'Louisiana': 'LA', 'Maine': 'ME', 'Maryland': 'MD',
    'Massachusetts': 'MA', 'Michigan': 'MI', 'Minnesota': 'MN', 'Mississippi': 'MS',
    'Missouri': 'MO', 'Montana': 'MT', 'Nebraska': 'NE', 'Nevada': 'NV', 'New Hampshire': 'NH',
    'New Jersey': 'NJ', 'New Mexico': 'NM', 'New York': 'NY', 'North Carolina': 'NC',
    'North Dakota': 'ND', 'Ohio': 'OH', 'Oklahoma': 'OK', 'Oregon': 'OR', 'Pennsylvania': 'PA',
    'Rhode Island': 'RI', 'South Carolina': 'SC', 'South Dakota': 'SD', 'Tennessee': 'TN',
    'Texas': 'TX', 'Utah': 'UT', 'Vermont': 'VT', 'Virginia': 'VA', 'Washington': 'WA',
    'West Virginia': 'WV', 'Wisconsin': 'WI', 'Wyoming': 'WY'
}

# External downloads (not included in this repo): the AFDC station locator
# historical-day export and the US Census cartographic boundary shapefile.
AFDC_PATH = (
    REPO_ROOT / "source_data" / "afdc_station_locator"
    / "alt_fuel_stations_historical_day (Dec 31 2025).csv"
)

# 50 states + DC (District of Columbia); territories excluded from the station visual
VALID_STATES = set(state_abbreviation_map.values()) | {'DC'}

hfont = {'fontname': 'Helvetica'}

# ---- Load shapefile ----
BASE_GDF = gpd.read_file(REPO_ROOT / "source_data" / "geographic_map" / "cb_2018_us_state_500k")


def _draw_choropleth(parent_fig, gdf_data, variable, vmax, cbar_label):
    """
    Draw a US choropleth (contiguous 48 + AK inset + HI inset + colorbar)
    into *parent_fig* (a Figure or SubFigure).
    States with a count of 0 are coloured grey.
    """
    colormap = "YlOrBr"
    mapper = plt.cm.ScalarMappable(norm=LogNorm(vmin=1, vmax=vmax), cmap=plt.cm.YlOrBr)

    gdf = gdf_data.copy()
    gdf['_color'] = gdf[variable].apply(
        lambda x: mcolors.to_hex(mapper.to_rgba(max(1, x))) if x > 0 else '#808080'
    )
    visframe = gdf.to_crs({'init': 'epsg:2163'})

    # Main map axes (contiguous 48).
    # add_subplot replicates the default plt.subplots() margin layout
    # (left=0.125, bottom=0.11, right=0.9, top=0.88), which preserves the
    # empty lower-left corner used by the AK/HI insets.
    ax = parent_fig.add_subplot(1, 1, 1)
    ax.axis('off')
    # Note: plotting state-by-state avoids unusual coloring behavior with the
    # _color column when plotting the whole dataframe at once.
    for row in visframe.itertuples():
        if row.state not in ['AK', 'HI']:
            vf = visframe[visframe.state == row.state]
            c = gdf.loc[gdf.state == row.state, '_color'].iloc[0]
            vf.plot(color=c, linewidth=0.8, ax=ax, edgecolor='0.8')

    # Alaska inset
    akax = parent_fig.add_axes([0.1, 0.17, 0.2, 0.19])
    akax.axis('off')
    alaska = gdf[gdf.state == 'AK']
    alaska.clip(Polygon([(-170, 50), (-170, 72), (-140, 72), (-140, 50)])).plot(
        color=alaska['_color'].iloc[0], linewidth=0.8, ax=akax, edgecolor='0.8'
    )

    # Hawaii inset
    hiax = parent_fig.add_axes([0.28, 0.20, 0.1, 0.1])
    hiax.axis('off')
    hawaii = gdf[gdf.state == 'HI']
    hawaii.clip(Polygon([(-160, 0), (-160, 90), (-120, 90), (-120, 0)])).plot(
        color=hawaii['_color'].iloc[0], linewidth=0.8, ax=hiax, edgecolor='0.8'
    )

    # Colorbar
    cbax = parent_fig.add_axes([0.89, 0.21, 0.03, 0.31])
    cbax.set_title(cbar_label, **hfont, fontdict={'fontsize': '15', 'fontweight': '0'})
    sm = plt.cm.ScalarMappable(cmap=colormap, norm=LogNorm(vmin=1, vmax=vmax))
    sm._A = []
    parent_fig.colorbar(
        sm, cax=cbax, format=FuncFormatter(lambda v, _: f"{int(v):,}")
    )
    cbax.tick_params(labelsize=16)


# ---- PIL helpers for the combined figure ----
DPI = 400

def _fig_to_pil(fig):
    """Render a matplotlib figure to a PIL Image (bbox_inches='tight')."""
    buf = io.BytesIO()
    fig.savefig(buf, dpi=DPI, bbox_inches='tight', format='png')
    buf.seek(0)
    img = Image.open(buf).copy()
    buf.close()
    return img

def _add_panel_label(img, label):
    """Overlay a bold panel label in the top-right corner of a PIL Image."""
    img = img.copy()
    draw = ImageDraw.Draw(img)
    font_size = max(60, img.width // 50)  # ~36 pt at 400 dpi / 18-inch figure
    try:
        _fp = fm.FontProperties(family='Helvetica', weight='bold')
        font = ImageFont.truetype(fm.findfont(_fp), font_size)
    except Exception:
        font = ImageFont.load_default()
    margin = img.width // 60
    bbox = draw.textbbox((0, 0), label, font=font)
    x = img.width - (bbox[2] - bbox[0]) - margin
    y = margin
    draw.text((x, y), label, fill='black', font=font)
    return img


# ---- Pre-compute AFDC L2 station counts ----
afdc_raw = pd.read_csv(
    AFDC_PATH, low_memory=False,
    usecols=['State', 'EV Level2 EVSE Num']
)

def _afdc_station_counts(afdc_df, evse_col):
    """Count AFDC stations per state that have at least one EVSE of *evse_col* type.
    Restricted to the 50 states + DC; territories are excluded."""
    has_evse = afdc_df[evse_col].fillna(0) > 0
    counts = (
        afdc_df[has_evse & afdc_df['State'].isin(VALID_STATES)]
        .groupby('State').size()
        .reset_index(name='number_of_stations')
        .rename(columns={'State': 'state'})
    )
    for abbr in VALID_STATES:
        if abbr not in counts['state'].values:
            counts.loc[len(counts)] = [abbr, 0]
    return counts

afdc_station_counts = _afdc_station_counts(afdc_raw, 'EV Level2 EVSE Num')
afdc_cbar_label = 'Number of L2\ncharging stations'


# ---- Main ----
# --- Panel A: daily profile counts ---
csv_file_location = SCRIPT_DIR / "data" / profile_data_date / "L2_state_counts.csv"

df = pd.read_csv(csv_file_location)[['state', 'count']]
df.columns = ['state', 'number_of_charging_profiles']
df['state'] = df['state'].map(state_abbreviation_map)
for abbr in state_abbreviation_map.values():
    if abbr not in df['state'].values:
        df.loc[len(df)] = [abbr, 0]

profile_gdf = BASE_GDF.merge(df, left_on='STUSPS', right_on='state')
profile_vmax = profile_gdf['number_of_charging_profiles'].max()

# --- Panel B: AFDC L2 station counts ---
station_gdf = BASE_GDF.merge(afdc_station_counts, left_on='STUSPS', right_on='state')
station_vmax = station_gdf['number_of_stations'].max()

# --- Individual figure A (profiles) ---
fig_a = plt.figure(figsize=(18, 14))
_draw_choropleth(
    fig_a, profile_gdf, 'number_of_charging_profiles',
    profile_vmax, 'Number of charging\nstation daily profiles'
)
path_a = os.path.join(SAVE_DIR, 'L2_daily_charging_profiles_by_state.png')
fig_a.savefig(path_a, dpi=DPI, bbox_inches='tight')
img_a = _fig_to_pil(fig_a)
plt.close(fig_a)
print(f"Saved {path_a}")

# --- Individual figure B (station counts) ---
fig_b = plt.figure(figsize=(18, 14))
_draw_choropleth(
    fig_b, station_gdf, 'number_of_stations',
    station_vmax, afdc_cbar_label
)
path_b = os.path.join(SAVE_DIR, 'L2_station_counts_by_state.png')
fig_b.savefig(path_b, dpi=DPI, bbox_inches='tight')
img_b = _fig_to_pil(fig_b)
plt.close(fig_b)
print(f"Saved {path_b}")

# --- Combined figure: pixel-stack A and B, add labels ---
# Using PIL guarantees zero extra whitespace between panels; each image
# is already tight-trimmed so the maps sit flush against each other.
img_a_labeled = _add_panel_label(img_a, 'A')
img_b_labeled = _add_panel_label(img_b, 'B')
w = max(img_a_labeled.width, img_b_labeled.width)
combined = Image.new('RGB', (w, img_a_labeled.height + img_b_labeled.height), 'white')
combined.paste(img_a_labeled, (0, 0))
combined.paste(img_b_labeled, (0, img_a_labeled.height))
out_path = os.path.join(SAVE_DIR, 'L2_combined_profiles_and_stations.png')
combined.save(out_path)
print(f"Saved {out_path}")


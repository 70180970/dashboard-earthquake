"""Settings for the dashboard: file, column roles, labels, bins and colours.

To use another CSV, start here. Extra numeric columns need no change at all:
they appear in the chart pickers and the correlation heatmap by themselves.
"""
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "query.csv"

TITLE = "Seismic Activity Dashboard: Pakistan and the Hindu Kush Region"
DESCRIPTION = (
    "Magnitude 4+ earthquakes between 20-40°N and 60-80°E since January 2016, from the "
    "U.S. Geological Survey catalogue. Every filter in the sidebar updates every chart."
)
SOURCE = "Data: U.S. Geological Survey, ANSS Comprehensive Earthquake Catalog (public domain)."

# Column roles
DATE = "time"
VALUE = "mag"
DEPTH = "depth"
LAT, LON = "latitude", "longitude"
TEXT = "place"
ID = "id"
MAG_TYPE = "magType"
EVENT_TYPE = "type"
STATIONS = "nst"

# Columns created during cleaning
COUNTRY = "country"
DEPTH_CLASS = "depth_class"
MAG_CLASS = "mag_class"
FIXED_DEPTH = "depth_is_default"

LABELS = {
    "mag": "Magnitude",
    "depth": "Depth (km)",
    "latitude": "Latitude (°N)",
    "longitude": "Longitude (°E)",
    "nst": "Stations used (location)",
    "gap": "Azimuthal gap (°)",
    "dmin": "Nearest station (°)",
    "rms": "Travel-time residual (s)",
    "horizontalError": "Horizontal error (km)",
    "depthError": "Depth error (km)",
    "magError": "Magnitude error",
    "magNst": "Stations used (magnitude)",
    "distance_km": "Distance to named place (km)",
    "country": "Country",
    "depth_class": "Depth class",
    "mag_class": "Magnitude class",
    "magType": "Magnitude type",
}

# Physically possible values. Rows outside these are removed as errors.
VALID_RANGES = {VALUE: (-2, 10), DEPTH: (-5, 800), LAT: (-90, 90), LON: (-180, 180)}

# Standard seismological depth classes: shallow < 70, intermediate 70-300, deep > 300 km
DEPTH_BINS = [-10, 70, 300, 800]
DEPTH_NAMES = ["Shallow (<70 km)", "Intermediate (70-300 km)", "Deep (300+ km)"]
MAG_BINS = [-3, 5, 6, 7, 11]
MAG_NAMES = ["Below 5.0", "5.0-5.9", "6.0-6.9", "7.0+"]

DEFAULT_DEPTH_KM = 10.0
BORDER = "Border region"
OTHER = "Other"
TOP_COUNTRIES = 5

# Colours, checked for colour-blind safety. A country keeps its colour under every filter.
BLUE = "#257de0"
CATEGORICAL = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"]
NEUTRAL = "#9c9c9c"
DEPTH_COLORS = dict(zip(DEPTH_NAMES, ["#84b9f3", "#257de0", "#0e3d7e"]))
DIVERGING = ["#1757ac", "#84b9f3", "#efefef", "#f0a0a0", "#dc3c3d"]
INK, INK_SOFT, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def label(column: str) -> str:
    """Readable name for a column, falling back to the column name itself."""
    return LABELS.get(column, column.replace("_", " ").capitalize())

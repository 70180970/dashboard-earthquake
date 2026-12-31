# Seismic Activity Dashboard: Pakistan and the Hindu Kush Region

An interactive dashboard of 4,015 earthquakes of magnitude 4 and above, from January 2016 to December 2026.
It is built with Pandas, Matplotlib, Seaborn and Streamlit, with PyDeck for the interactive map.

## Main insights

1. **Deep earthquakes sit in one narrow zone.** 53% of events are 70 km or deeper, mostly below the Hindu Kush near 36-37°N. Elsewhere most events are shallow.
2. **Activity comes in bursts.** October 2023 was the busiest month, with 92 events against an average of about 30. More than half were within 100 km of the first magnitude 6.3 event near Herat.
3. **A few events release most of the energy.** The 10 strongest account for about 52% of the estimated total.
4. **Raw data can mislead.** 1,206 events (30%) are listed at exactly 10 km, which is a default and not a measurement. Without them, Pakistan's median depth changes from 10 km to 35 km.

## Install and run

Needs Python 3.12 or newer.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS or Linux
pip install -r requirements.txt
streamlit run app.py
```

The dashboard opens at http://localhost:8501.

To run the tests or the notebook:

```bash
pip install -r requirements-dev.txt
pytest
```

## Dataset

| | |
|---|---|
| Source | U.S. Geological Survey (USGS), ANSS Comprehensive Earthquake Catalog |
| Search page | https://earthquake.usgs.gov/earthquakes/search/ |
| Exact download | [CSV query](https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&starttime=2016-01-01&endtime=2026-12-31&minlatitude=20&maxlatitude=40&minlongitude=60&maxlongitude=80&minmagnitude=4) |
| Downloaded | 31 December 2026 |
| License | U.S. Public Domain ([USGS policy](https://www.usgs.gov/information-policies-and-instructions/copyrights-and-credits)). Credit: U.S. Geological Survey |
| Size | 4,015 rows, 22 columns |
| File | `data/query.csv`, original file name |

USGS revises its catalogue, so a new download may differ slightly.

## Cleaning

| Problem | Rows | Decision |
|---|---|---|
| Letters replaced by `?` in place names | 771 | 731 repaired where exactly one correct spelling in the file fits; 40 left alone |
| Country hidden inside the place text | 4,015 | Extracted to its own column; areas naming several countries become "Border region" |
| Depth listed at exactly 10 km | 1,206 | Kept and flagged; can be hidden in the sidebar |
| Station count (`nst`) missing | 2,297 | Left empty: it is missing for whole years, so filling it would invent data |
| Magnitude error fields missing | 12 | Left empty |
| Columns with a single value | 5 columns | Dropped |

Duplicates, bad dates, impossible values and non-earthquake events are also checked. This file had none.

## Dashboard

**Filters** (each one updates every chart): date range, country, depth class, magnitude type, magnitude, depth,
place search, hide default depths, and a reset button.

**Charts:** pie, histogram, line, bar, scatter, box, heatmap, area, count and violin, plus bubble, funnel and pair plots.
There is also an interactive map, an activity calendar, a timeline of strong earthquakes and a Gutenberg-Richter recurrence chart.

The interactive map loads its background from CARTO and OpenStreetMap, so it needs an internet connection.

## Project structure

```
data/query.csv            original dataset
notebooks/analysis.ipynb  exploratory analysis with conclusions
app.py                    dashboard layout and controls
charts.py                 one function per chart
filters.py                loading, cleaning and filtering
analysis.py               KPIs, findings and statistics
config.py                 file path, column names, labels and colours
style.css                 banner and card styling
tests/                    automated tests
```

**Using other data:** extra numeric columns appear in the chart pickers and heatmap automatically. For a CSV with
different column names, change the names in `config.py`. For a different subject, also change the cleaning steps in `filters.py`.

## Limits

- Only magnitude 4+ is included, and the smallest of these are under-recorded.
- The area is a rectangle that cuts through countries, so counts are not national totals.
- Magnitude types are mixed (`mb` and `mw`), which affects the b-value.
- Energy is an approximation: log10(E) = 1.5M + 4.8.
- This describes past events. It does not predict earthquakes.

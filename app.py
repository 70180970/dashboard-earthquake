"""Streamlit dashboard. Run with: streamlit run app.py"""
from io import BytesIO
from pathlib import Path

import streamlit as st

import analysis
import charts
import config as c
import filters

st.set_page_config(page_title=c.TITLE, page_icon=":material/earthquake:", layout="wide")
st.html(f"<style>{(Path(__file__).parent / 'style.css').read_text(encoding='utf-8')}</style>")

HERO = f"""
<div class="hero">
  <div class="pulse"><i></i><i></i></div>
  <div>
    <p class="eyebrow">USGS earthquake catalogue, 2016-2026</p>
    <h1>{c.TITLE}</h1>
    <p>{c.DESCRIPTION}</p>
  </div>
</div>
"""


@st.cache_data
def get_data():
    return filters.clean(filters.load_raw())


@st.cache_data(max_entries=400, show_spinner=False)
def render(chart: str, chosen: str, args: tuple, _df) -> bytes:
    """Draw one chart as PNG. Cached by chart and filters, so repeated views are instant."""
    image = BytesIO()
    getattr(charts, chart)(_df, *args).savefig(image, format="png", dpi=160)
    return image.getvalue()


def show(chart: str, *args, caption: str | None = None) -> None:
    """Place one chart in its own card. `chart` is a function name in charts.py."""
    with st.container(key=f"card_{chart}"):
        st.image(render(chart, repr(selected), args, view), width="stretch")
        if caption:
            st.caption(caption)


data, report = get_data()
ALL = "All"
first_day, last_day = data[c.DATE].min().date(), data[c.DATE].max().date()
mag_limits = (float(data[c.VALUE].min()), float(data[c.VALUE].max()))
depth_limits = (0, int(data[c.DEPTH].max()) + 1)
numbers = filters.numeric_columns(data)

DEFAULTS = {
    "dates": (first_day, last_day), "countries": [], "depth_class": ALL, "mag_types": [],
    "magnitude": mag_limits, "depth": depth_limits, "search": "", "measured": False,
}
for key, value in DEFAULTS.items():
    st.session_state.setdefault(key, value)


def reset_filters() -> None:
    st.session_state.update(DEFAULTS)


with st.sidebar:
    st.header("Filters")
    st.button("Reset all filters", icon=":material/restart_alt:", on_click=reset_filters, width="stretch")
    st.date_input("Date range", key="dates", min_value=first_day, max_value=last_day, format="DD/MM/YYYY")
    st.multiselect("Country", data[c.COUNTRY].value_counts().index, key="countries", placeholder="All countries")
    st.selectbox("Depth class", [ALL, *c.DEPTH_NAMES], key="depth_class")
    st.multiselect("Magnitude type", sorted(data[c.MAG_TYPE].unique()), key="mag_types", placeholder="All types",
                   help="The method used to calculate magnitude. mb = body wave; mw types = moment magnitude.")
    st.slider("Magnitude", *mag_limits, key="magnitude", step=0.1, format="%.1f")
    st.slider("Depth (km)", *depth_limits, key="depth")
    st.text_input("Search place", key="search", placeholder="e.g. Chaman or Herat")
    st.toggle("Hide default 10 km depths", key="measured",
              help="Many events are listed at exactly 10 km because the real depth could not be measured.")

state = st.session_state
if len(state.dates) < 2:
    st.info("Choose an end date to finish the date range.")
    st.stop()

selected = filters.Filters(
    dates=tuple(state.dates), countries=tuple(state.countries),
    depth_class=None if state.depth_class == ALL else state.depth_class,
    mag_types=tuple(state.mag_types), magnitude=state.magnitude, depth=state.depth,
    search=state.search, measured_depth_only=state.measured,
)
view = filters.apply_filters(data, selected)

st.html(HERO)

if view.empty:
    st.warning("No earthquakes match these filters. Widen a filter or press **Reset all filters**.")
    st.stop()

k = analysis.kpis(view)
cards = [
    (":material/public: Total earthquakes", f"{k['total']:,}", f"{k['total'] / len(data):.0%} of all records"),
    (":material/speed: Average magnitude", f"{k['mean_mag']:.2f}", f"Lowest M{view[c.VALUE].min():.1f}"),
    (":material/vertical_align_bottom: Median depth", f"{k['median_depth']:.0f} km", f"Shallowest {view[c.DEPTH].min():.0f} km"),
    (":material/crisis_alert: Strongest", f"M{k['strongest'][c.VALUE]:.1f}",
     f"{k['strongest'][c.TEXT]}, {k['strongest'][c.DATE]:%d %b %Y}"),
    (":material/south: Deepest", f"{k['deepest'][c.DEPTH]:.0f} km",
     f"{k['deepest'][c.TEXT]}, {k['deepest'][c.DATE]:%d %b %Y}"),
]
for i, (column, (name, value, note)) in enumerate(zip(st.columns(len(cards)), cards)):
    with column.container(key=f"kpi_{i}", height="stretch"):
        st.metric(name, value)
        st.caption(note)

dashboard, quality, table = st.tabs(["Dashboard", "Data cleaning", "Data table"])

with dashboard:
    left, right = st.columns([2, 1])
    with left.container(key="card_map", height="stretch"):
        st.subheader("Explore the map")
        st.pydeck_chart(charts.interactive_map(view), height=460)
        st.caption("Hover over a circle for details; scroll to zoom. Bigger circles are stronger, darker circles are deeper.")
    with right.container(key="card_findings", height="stretch"):
        st.subheader("Key findings")
        st.markdown("\n".join(f"- {line}" for line in analysis.findings(view)))

    st.subheader("Overview")
    left, right = st.columns(2)
    with left:
        show("count_country")
    with right:
        show("pie_depth")

    st.subheader("Trends over time")
    main_countries = data.loc[data[c.COUNTRY] != c.BORDER, c.COUNTRY].value_counts().index[:c.TOP_COUNTRIES].tolist()
    left, right = st.columns(2)
    with left:
        show("line_trend")
        show("strong_timeline")
    with right:
        show("area_cumulative", main_countries)
        show("calendar")
    st.caption("The sharpest peaks come mostly from local sequences: strong events followed by many smaller ones nearby.")

    st.subheader("Distributions")
    column = st.selectbox("Histogram column", numbers, index=numbers.index(c.VALUE), format_func=c.label, width=320)
    left, right = st.columns(2)
    with left:
        show("histogram", column)
        show("box_depth")
    with right:
        show("violin_magnitude")
        show("bar_median_depth")
    st.caption("Depth medians include events listed at the default 10 km. "
               "Turn on **Hide default 10 km depths** in the sidebar to see measured depths only.")

    st.subheader("Relationships")
    a, b, _ = st.columns([1, 1, 2])
    x = a.selectbox("Scatter: horizontal", numbers, index=numbers.index(c.LAT), format_func=c.label)
    y = b.selectbox("Scatter: vertical", numbers, index=numbers.index(c.DEPTH), format_func=c.label)
    left, right = st.columns(2)
    with left:
        side_view = ("This is a side view through the ground. In the full catalogue, the column of deep events near "
                     "36-37°N is the Hindu Kush, and the flat row at 10 km is the default depth.")
        show("scatter", x, y, caption=side_view if (x, y) == (c.LAT, c.DEPTH) else None)
        show("recurrence", caption="A b-value near 1 is typical worldwide. This catalogue mixes magnitude types, and mb "
             "underestimates large events, which likely makes the line steeper. Do not read it as a forecast.")
    with right:
        show("bubble_map")
        show("funnel")
    show("heatmap", numbers, caption="Correlation shows that two columns move together, not that one causes the other.")
    with st.expander("Pair plot"):
        show("pair_plot", [c.VALUE, c.DEPTH, "gap", "magError"])

with quality:
    st.subheader("What was checked and changed")
    st.markdown(f"The raw file has **{report.rows_in:,}** rows. **{report.rows_out:,}** remain after cleaning.")
    st.dataframe(report.table(), hide_index=True, width="stretch")
    st.subheader("Missing values in the current selection")
    missing = view.drop(columns="search_text").isna().sum()
    missing = missing[missing > 0].rename("Missing").rename_axis("Column").reset_index()
    missing["Share"] = (missing["Missing"] / len(view)).map("{:.1%}".format)
    if missing.empty:
        st.success("No missing values in this selection.")
    else:
        st.dataframe(missing, hide_index=True, width="stretch")

with table:
    shown = view.drop(columns="search_text").sort_values(c.DATE, ascending=False)
    st.dataframe(shown, hide_index=True, width="stretch", height=520)
    st.download_button("Download these rows as CSV", shown.to_csv(index=False).encode("utf-8-sig"),
                       "earthquakes_filtered.csv", "text/csv", icon=":material/download:")

st.divider()
st.caption(f"{c.SOURCE} Times are in UTC. Country names follow the USGS place text.")

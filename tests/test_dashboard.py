"""Tests for the charts and for the running app."""
from pathlib import Path

import pytest
from matplotlib.figure import Figure
from streamlit.testing.v1 import AppTest

import charts
import config as c
import filters

APP = str(Path(__file__).parents[1] / "app.py")
MAIN = ["Afghanistan", "Tajikistan", "Pakistan", "India", "Kyrgyzstan"]


@pytest.fixture(scope="module")
def data():
    return filters.clean(filters.load_raw())[0]


def every_chart(df, numbers):
    yield charts.pie_depth(df)
    yield charts.count_country(df)
    yield charts.bar_median_depth(df)
    yield charts.line_trend(df)
    yield charts.area_cumulative(df, MAIN)
    yield charts.histogram(df, c.VALUE)
    yield charts.histogram(df, c.STATIONS)
    yield charts.box_depth(df)
    yield charts.calendar(df)
    yield charts.strong_timeline(df)
    yield charts.violin_magnitude(df)
    yield charts.scatter(df, c.LAT, c.DEPTH)
    yield charts.bubble_map(df)
    yield charts.heatmap(df, numbers)
    yield charts.recurrence(df)
    yield charts.funnel(df)
    yield charts.pair_plot(df, [c.VALUE, c.DEPTH, "gap", "magError"])


@pytest.mark.parametrize("rows", [1, 2, 12, 300, None])
def test_charts_draw_with_any_number_of_rows(data, rows):
    part = data if rows is None else data.head(rows)
    for fig in every_chart(part, filters.numeric_columns(data)):
        assert isinstance(fig, Figure)
        fig.canvas.draw()


def test_charts_have_titles(data):
    for fig in every_chart(data, filters.numeric_columns(data)):
        assert fig.get_suptitle() or fig.axes[0].get_title(loc="left")


def test_map_has_every_selected_event(data):
    assert len(charts.interactive_map(data).layers[0].data) == len(data)


def test_extra_columns_need_no_code_change():
    raw = filters.load_raw()
    raw["felt_reports"] = range(len(raw))
    cleaned, _ = filters.clean(raw)
    numbers = filters.numeric_columns(cleaned)
    assert "felt_reports" in numbers
    charts.histogram(cleaned, "felt_reports").canvas.draw()
    charts.heatmap(cleaned, numbers).canvas.draw()


@pytest.fixture(scope="module")
def app():
    running = AppTest.from_file(APP, default_timeout=60).run()
    assert not running.exception
    return running


def total(app) -> int:
    return int(app.metric[0].value.replace(",", ""))


def test_filters_change_the_app_and_reset_restores_it(app):
    everything = total(app)
    app.multiselect(key="countries").set_value(["Pakistan"])
    app.selectbox(key="depth_class").set_value(c.DEPTH_NAMES[0])
    app.multiselect(key="mag_types").set_value(["mb"])
    app.slider(key="magnitude").set_value((4.5, 6.0))
    app.text_input(key="search").set_value("pakistan")
    app.toggle(key="measured").set_value(True)
    app.run()
    assert not app.exception and 0 < total(app) < everything
    app.sidebar.button[0].click().run()
    assert not app.exception and total(app) == everything
    assert app.multiselect(key="countries").value == [] and app.text_input(key="search").value == ""


def test_no_matches_shows_a_message(app):
    app.text_input(key="search").set_value("zzzz").run()
    assert not app.exception and app.warning
    app.sidebar.button[0].click().run()

"""Tests for cleaning, filters and statistics."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

import analysis
import config as c
import filters
from filters import Filters, apply_filters


@pytest.fixture(scope="module")
def raw():
    return filters.load_raw()


@pytest.fixture(scope="module")
def data(raw):
    return filters.clean(raw)[0]


def test_dataset_meets_the_brief(raw):
    assert len(raw) >= 1000 and raw.shape[1] >= 10


def test_cleaning_removes_bad_rows(raw):
    good = raw.head(20)
    bad = pd.concat([good, good.head(2), good.iloc[[5, 6, 7]].assign(id=["a", "b", "c"])], ignore_index=True)
    bad["time"] = bad["time"].astype(object)
    bad.loc[22, "time"] = "not a date"
    bad.loc[23, "mag"] = 99
    bad.loc[24, "type"] = "quarry blast"
    cleaned, report = filters.clean(bad)
    assert len(cleaned) == 20
    assert report.rows_in == 25 and report.rows_out == 20


def test_cleaning_does_not_change_the_raw_data(raw):
    before = raw.copy()
    filters.clean(raw)
    pd.testing.assert_frame_equal(raw, before)


def test_place_repair_only_when_one_safe_match():
    places = pd.Series(["5 km N of Ashk?sham, X", "9 km S of Ashkāsham, X", "1 km E of Q?t, X",
                        "1 km E of Qāt, X", "1 km E of Qūt, X", "3 km W of Z?bol, Y", "3 km W of Zabol, Y"])
    fixed = filters.repair_place_names(places)
    assert fixed[0] == "5 km N of Ashkāsham, X"
    assert fixed[2] == "1 km E of Q?t, X"      # two possible names
    assert fixed[5] == "3 km W of Z?bol, Y"    # plain 'a' would not have been lost


def test_country_extraction():
    places = pd.Series(["5 km N of A, Pakistan", "1 km S of B, Tajikistan", "southwestern Pakistan",
                        "Pakistan-Tajikistan border region", "eastern Kashmir"])
    assert filters.extract_country(places).tolist() == ["Pakistan", "Tajikistan", "Pakistan", c.BORDER, c.BORDER]


def test_depth_class_edges(data):
    assert (data.loc[data[c.DEPTH] < 70, c.DEPTH_CLASS] == c.DEPTH_NAMES[0]).all()
    assert (data.loc[data[c.DEPTH] >= 300, c.DEPTH_CLASS] == c.DEPTH_NAMES[2]).all()
    assert data[[c.DEPTH_CLASS, c.MAG_CLASS, c.COUNTRY]].notna().all().all()


def test_no_filters_keeps_everything(data):
    assert len(apply_filters(data, Filters())) == len(data)


@pytest.mark.parametrize("chosen, check", [
    (Filters(dates=(date(2023, 10, 7), date(2023, 10, 7))), lambda d: d[c.DATE].dt.date.eq(date(2023, 10, 7))),
    (Filters(countries=("Pakistan", "India")), lambda d: d[c.COUNTRY].isin(["Pakistan", "India"])),
    (Filters(depth_class=c.DEPTH_NAMES[1]), lambda d: d[c.DEPTH].between(70, 300, inclusive="left")),
    (Filters(mag_types=("mww",)), lambda d: d[c.MAG_TYPE].eq("mww")),
    (Filters(magnitude=(5.0, 5.9)), lambda d: d[c.VALUE].between(5.0, 5.9)),
    (Filters(depth=(50, 100)), lambda d: d[c.DEPTH].between(50, 100)),
    (Filters(search="chaman"), lambda d: d[c.TEXT].str.contains("Chaman")),
    (Filters(measured_depth_only=True), lambda d: d[c.DEPTH].ne(10)),
])
def test_each_filter_keeps_exactly_the_right_rows(data, chosen, check):
    result = apply_filters(data, chosen)
    assert 0 < len(result) < len(data)
    assert len(result) == check(data).sum() and check(result).all()


def test_search_ignores_accents_case_and_symbols(data):
    assert len(apply_filters(data, Filters(search="ASHKASHAM"))) == data[c.TEXT].str.contains("Ashkāsham").sum() > 0
    assert apply_filters(data, Filters(search="(")).empty  # must not be read as a regular expression


def test_b_value_recovers_a_known_answer():
    rng = np.random.default_rng(1)
    simulated = pd.Series(3.95 + rng.exponential(np.log10(np.e) / 1.0, 20_000)).round(1)  # true b = 1.0
    assert analysis.fit_gutenberg_richter(simulated).b == pytest.approx(1.0, abs=0.05)
    assert analysis.fit_gutenberg_richter(simulated.head(10)) is None


def test_kpis_match_the_data(data):
    k = analysis.kpis(data)
    assert k["total"] == len(data)
    assert k["strongest"][c.VALUE] == data[c.VALUE].max() and k["deepest"][c.DEPTH] == data[c.DEPTH].max()

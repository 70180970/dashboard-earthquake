"""Data loading, cleaning and filtering. No Streamlit code lives here."""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

import config as c

PLACE_PATTERN = r"^(?P<distance_km>\d+(?:\.\d+)?)\s*km\s+(?P<direction>[NSEW]{1,3})\s+of\s+(?P<near>.+)$"


@dataclass
class CleaningReport:
    """Log of what each cleaning step found and did."""

    rows_in: int = 0
    rows_out: int = 0
    steps: list[dict] = field(default_factory=list)

    def add(self, issue: str, rows: int, action: str) -> None:
        self.steps.append({"Check": issue, "Rows affected": int(rows), "What was done": action})

    def table(self) -> pd.DataFrame:
        return pd.DataFrame(self.steps)


def load_raw(path=c.DATA_FILE) -> pd.DataFrame:
    """Read the CSV exactly as downloaded."""
    return pd.read_csv(path, encoding="utf-8")


def strip_accents(text: str) -> str:
    """'Ashkāsham' -> 'ashkasham', so a search works without special letters."""
    decomposed = unicodedata.normalize("NFKD", str(text))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).casefold()


def repair_place_names(places: pd.Series) -> pd.Series:
    """Restore letters that the source replaced with '?'.

    'Ashk?sham' is repaired only if exactly one correctly spelled name in the same
    file fits ('Ashkāsham'), with a non-ASCII letter where the '?' is. Names with no
    match, or more than one, are left alone instead of guessed.
    """
    names = places.str.replace(r"^.*?\bof\s+", "", regex=True)
    good = [n for n in names.dropna().unique() if "?" not in n]
    fixes = {}
    for bad in (n for n in names.dropna().unique() if "?" in n):
        pattern = re.compile("".join(r"[^\x00-\x7f]" if ch == "?" else re.escape(ch) for ch in bad))
        matches = [n for n in good if pattern.fullmatch(n)]
        if len(matches) == 1:
            fixes[bad] = matches[0]
    return pd.Series(
        [p.replace(n, fixes[n]) if n in fixes else p for p, n in zip(places, names)],
        index=places.index,
    )


def extract_country(places: pd.Series) -> pd.Series:
    """Country from the USGS place text.

    'X, Pakistan' -> Pakistan. Text without a comma is matched against the countries
    already seen; anything naming several areas becomes 'Border region'.
    """
    after_comma = places.str.extract(r",\s*([^,]+)$")[0].str.strip()
    known = sorted(after_comma.dropna().unique())

    def from_text(text: str) -> str:
        found = [k for k in known if k in str(text)]
        return found[0] if len(found) == 1 and "-" not in str(text) else c.BORDER

    return after_comma.where(after_comma.notna(), places.map(from_text))


def clean(raw: pd.DataFrame) -> tuple[pd.DataFrame, CleaningReport]:
    """Clean the raw catalogue, add derived columns and log every step."""
    df = raw.copy()
    report = CleaningReport(rows_in=len(df))

    text_cols = df.select_dtypes(include=["object", "string"]).columns
    changed = pd.Series(False, index=df.index)
    for col in text_cols:
        tidy = df[col].str.strip().str.replace(r"\s+", " ", regex=True)
        changed |= tidy.ne(df[col]) & df[col].notna()
        df[col] = tidy
    report.add("Extra spaces in text", changed.sum(), "Trimmed")

    repeated = df.duplicated() | (df.duplicated(c.ID) if c.ID in df else False)
    df = df[~repeated]
    report.add("Duplicate rows or event IDs", repeated.sum(), "Removed, first copy kept")

    df[c.DATE] = pd.to_datetime(df[c.DATE], utc=True, errors="coerce", format="ISO8601")
    for col in c.VALID_RANGES:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    unusable = df[[c.DATE, *c.VALID_RANGES]].isna().any(axis=1)
    df = df[~unusable]
    report.add("Unreadable date, magnitude, depth or location", unusable.sum(), "Removed")

    impossible = pd.Series(False, index=df.index)
    for col, (low, high) in c.VALID_RANGES.items():
        impossible |= ~df[col].between(low, high)
    df = df[~impossible]
    report.add("Physically impossible values", impossible.sum(), "Removed")

    if c.EVENT_TYPE in df:
        not_quake = df[c.EVENT_TYPE].ne("earthquake")
        df = df[~not_quake]
        report.add("Events that are not earthquakes (blasts etc.)", not_quake.sum(), "Removed")

    df = df.copy()
    df[c.TEXT] = df[c.TEXT].fillna("Unknown")
    broken = df[c.TEXT].str.contains("?", regex=False)
    df[c.TEXT] = repair_place_names(df[c.TEXT])
    still_broken = df[c.TEXT].str.contains("?", regex=False)
    report.add("Place names with letters lost as '?'", broken.sum(),
               f"{broken.sum() - still_broken.sum()} repaired from a matching name; "
               f"{still_broken.sum()} left as they are (no single safe match)")

    no_country = ~df[c.TEXT].str.contains(",", regex=False)
    df[c.COUNTRY] = extract_country(df[c.TEXT])
    df["distance_km"] = df[c.TEXT].str.extract(PLACE_PATTERN)["distance_km"].astype(float)
    report.add("Country not in its own column", len(df),
               f"Extracted from the place text; {no_country.sum()} rows used a different format")

    default_depth = df[c.DEPTH].eq(c.DEFAULT_DEPTH_KM)
    df[c.FIXED_DEPTH] = default_depth
    report.add("Depth is exactly 10 km", default_depth.sum(),
               "Kept and flagged: a value this common is a default, not a measurement")

    if c.STATIONS in df and df[c.STATIONS].isna().any():
        report.add("Station count (nst) missing", df[c.STATIONS].isna().sum(),
                   "Left empty: missing for whole years, so filling it would invent data")
    others = [col for col in raw.columns if col in df and col != c.STATIONS and df[col].isna().any()]
    if others:
        report.add("Other missing values", df[others].isna().any(axis=1).sum(),
                   f"Left empty in {', '.join(others)}; each chart skips them")

    constant = [col for col in raw.columns if col in df and df[col].nunique(dropna=False) == 1]
    if len(df) > 1 and constant:
        df = df.drop(columns=constant)
        report.add("Columns with one single value", len(df), f"Dropped: {', '.join(constant)}")

    df[c.DEPTH_CLASS] = pd.cut(df[c.DEPTH], c.DEPTH_BINS, labels=c.DEPTH_NAMES, right=False)
    df[c.MAG_CLASS] = pd.cut(df[c.VALUE], c.MAG_BINS, labels=c.MAG_NAMES, right=False)
    df["search_text"] = df[c.TEXT].map(strip_accents)

    df = df.sort_values(c.DATE).reset_index(drop=True)
    report.rows_out = len(df)
    return df, report


def numeric_columns(df: pd.DataFrame) -> list[str]:
    """Numeric columns worth plotting, including any new ones in the file."""
    return [col for col in df.select_dtypes("number").columns if df[col].nunique() > 1]


@dataclass(frozen=True)
class Filters:
    """One set of sidebar choices. Empty or None means 'do not filter'."""

    dates: tuple[date, date] | None = None
    countries: tuple[str, ...] = ()
    depth_class: str | None = None
    mag_types: tuple[str, ...] = ()
    magnitude: tuple[float, float] | None = None
    depth: tuple[float, float] | None = None
    search: str = ""
    measured_depth_only: bool = False


def apply_filters(df: pd.DataFrame, f: Filters) -> pd.DataFrame:
    """Return the rows that pass every filter. All charts use this one result."""
    keep = pd.Series(True, index=df.index)
    if f.dates:
        keep &= df[c.DATE].dt.date.between(*f.dates)
    if f.countries:
        keep &= df[c.COUNTRY].isin(f.countries)
    if f.depth_class:
        keep &= df[c.DEPTH_CLASS].eq(f.depth_class)
    if f.mag_types:
        keep &= df[c.MAG_TYPE].isin(f.mag_types)
    if f.magnitude:
        keep &= df[c.VALUE].between(*f.magnitude)
    if f.depth:
        keep &= df[c.DEPTH].between(*f.depth)
    for word in strip_accents(f.search).split():
        keep &= df["search_text"].str.contains(word, regex=False)
    if f.measured_depth_only:
        keep &= ~df[c.FIXED_DEPTH]
    return df[keep]

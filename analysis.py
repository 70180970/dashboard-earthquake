"""Statistics behind the KPI cards, the written findings and the recurrence chart."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

import config as c

MIN_EVENTS_FOR_B = 50
BIN = 0.1


@dataclass(frozen=True)
class GutenbergRichter:
    """Fit of log10(N) = a - b*M, where N counts events of magnitude M or larger."""

    completeness: float
    b: float
    b_error: float
    a: float
    n: int


def fit_gutenberg_richter(magnitudes: pd.Series) -> GutenbergRichter | None:
    """Estimate the b-value by maximum likelihood (Aki 1965, with Utsu's bin correction).

    The magnitude of completeness is the most common magnitude plus 0.2, the usual
    correction to the maximum-curvature method. Returns None if there is too little data.
    """
    mags = magnitudes.dropna().round(1)
    if len(mags) < MIN_EVENTS_FOR_B:
        return None
    completeness = round(float(mags.mode().iloc[0]) + 0.2, 1)
    complete = mags[mags >= completeness - 1e-9]
    spread = complete.mean() - (completeness - BIN / 2)
    if len(complete) < MIN_EVENTS_FOR_B or complete.nunique() < 3:
        return None
    b = np.log10(np.e) / spread
    a = np.log10(len(complete)) + b * completeness
    return GutenbergRichter(completeness, float(b), float(b / np.sqrt(len(complete))), float(a), len(complete))


def cumulative_counts(magnitudes: pd.Series) -> pd.Series:
    """Number of events at or above each 0.1 magnitude step."""
    counts = magnitudes.dropna().round(1).value_counts().sort_index(ascending=False)
    return counts.cumsum().sort_index()


def energy_joules(magnitudes: pd.Series) -> pd.Series:
    """Approximate radiated energy: log10(E) = 1.5M + 4.8."""
    return 10 ** (1.5 * magnitudes + 4.8)


def kpis(df: pd.DataFrame) -> dict:
    """Headline numbers for the cards."""
    strongest, deepest = df.loc[df[c.VALUE].idxmax()], df.loc[df[c.DEPTH].idxmax()]
    return {
        "total": len(df),
        "mean_mag": df[c.VALUE].mean(),
        "median_depth": df[c.DEPTH].median(),
        "strongest": strongest,
        "deepest": deepest,
    }


def findings(df: pd.DataFrame) -> list[str]:
    """Plain-language findings, recalculated from whatever rows are selected."""
    out = []
    total = len(df)

    by_country = df[c.COUNTRY].value_counts()
    out.append(f"**{by_country.index[0]}** has the most events: {by_country.iloc[0]:,} of {total:,} "
               f"({by_country.iloc[0] / total:.0%}).")

    below_70 = (df[c.DEPTH] >= 70).mean()
    out.append(f"**{below_70:.0%}** of events start 70 km or more below the surface; "
               f"the median depth is {df[c.DEPTH].median():.0f} km.")

    per_day = df.groupby(df[c.DATE].dt.date).size()
    if per_day.max() >= 5:
        day = per_day.idxmax()
        top = df[df[c.DATE].dt.date == day].nlargest(1, c.VALUE).iloc[0]
        out.append(f"The busiest day was **{day:%d %b %Y}** with {per_day.max()} events. "
                   f"The largest that day was M{top[c.VALUE]:.1f}, {top[c.TEXT]}.")

    if total >= 20:
        energy = energy_joules(df[c.VALUE]).sort_values(ascending=False)
        out.append(f"The 10 strongest events released about **{energy.head(10).sum() / energy.sum():.0%}** "
                   "of the estimated energy of all selected events.")

    fit = fit_gutenberg_richter(df[c.VALUE])
    if fit:
        out.append(f"Each step up of one magnitude makes events about **{10 ** fit.b:.0f} times rarer** "
                   f"(b-value {fit.b:.2f} ± {fit.b_error:.2f}, from {fit.n:,} events of M{fit.completeness:.1f}+).")
    return out

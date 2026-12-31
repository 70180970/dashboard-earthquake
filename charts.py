"""Chart functions. Each takes the filtered data and returns a Matplotlib figure.

Figures are built with matplotlib.figure.Figure instead of pyplot, because pyplot
keeps shared state that is not safe when several people use the app at once.
"""
from __future__ import annotations

import matplotlib as mpl
import numpy as np
import pandas as pd
import pydeck as pdk
import seaborn as sns
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.dates import AutoDateLocator
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.ticker import FuncFormatter, MaxNLocator

import analysis
import config as c

STYLE = {
    "figure.facecolor": "white", "axes.facecolor": "white", "font.size": 11,
    "axes.titlesize": 13, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.titlepad": 12, "axes.labelsize": 11, "axes.labelcolor": c.INK_SOFT,
    "axes.edgecolor": c.AXIS, "axes.linewidth": 1, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": c.GRID, "grid.linewidth": 0.8, "grid.linestyle": "-",
    "text.color": c.INK, "xtick.color": c.INK_SOFT, "ytick.color": c.INK_SOFT,
    "xtick.labelsize": 10, "ytick.labelsize": 10, "legend.frameon": False, "legend.fontsize": 10,
}
mpl.rcParams.update(STYLE)

SIZE = (7.2, 4.4)
THOUSANDS = FuncFormatter(lambda v, _: f"{v:,.0f}")
CORRELATION_MAP = LinearSegmentedColormap.from_list("correlation", c.DIVERGING)

COUNT_MAP = LinearSegmentedColormap.from_list("count", ["#eef5fd", "#9dc8f7", "#257de0", "#0e3d7e"])


def new_figure(size=SIZE, **kwargs):
    fig = Figure(figsize=size, layout="constrained")
    return fig, fig.subplots(**kwargs)


def message(text: str, title: str) -> Figure:
    """Placeholder used when the filters leave too little data for a chart."""
    fig, ax = new_figure()
    ax.set_title(title)
    ax.axis("off")
    ax.text(0.5, 0.5, text, ha="center", va="center", color=c.INK_SOFT, transform=ax.transAxes)
    return fig


def _countries(df: pd.DataFrame, minimum: int = 1, limit: int = 8) -> list[str]:
    counts = df[c.COUNTRY].value_counts()
    return counts[counts >= minimum].index[:limit].tolist()


def _depth_classes(df: pd.DataFrame, minimum: int = 1) -> list[str]:
    counts = df[c.DEPTH_CLASS].value_counts()
    return [name for name in c.DEPTH_NAMES if counts.get(name, 0) >= minimum]


def _depth_legend(ax, classes: list[str], **kwargs) -> None:
    handles = [Line2D([], [], marker="o", ls="", ms=8, color=c.DEPTH_COLORS[k], label=k) for k in classes]
    ax.legend(handles=handles, **kwargs)


def pie_depth(df: pd.DataFrame) -> Figure:
    title = "Share of earthquakes by depth class"
    classes = _depth_classes(df)
    counts = df[c.DEPTH_CLASS].value_counts()[classes]
    fig, ax = new_figure()
    wedges, _ = ax.pie(counts, colors=[c.DEPTH_COLORS[k] for k in classes], startangle=90,
                       counterclock=False, wedgeprops={"edgecolor": "white", "linewidth": 2})
    names = [f"{k}: {n:,} ({n / counts.sum():.1%})" for k, n in counts.items()]
    fig.legend(wedges, names, loc="outside lower center")
    ax.set_title(title)
    return fig


def count_country(df: pd.DataFrame) -> Figure:
    order = _countries(df)
    fig, ax = new_figure()
    sns.countplot(df, y=c.COUNTRY, order=order, color=c.BLUE, saturation=1, width=0.6, ax=ax)
    ax.bar_label(ax.containers[0], fmt="{:,.0f}", padding=4, color=c.INK, fontsize=10)
    ax.set(title="Number of earthquakes by country", xlabel="Earthquakes", ylabel="")
    ax.margins(x=0.1)
    ax.xaxis.set_major_formatter(THOUSANDS)
    ax.xaxis.set_major_locator(MaxNLocator(5, integer=True))
    ax.grid(axis="y", visible=False)
    return fig


def bar_median_depth(df: pd.DataFrame, minimum: int = 5) -> Figure:
    title = "Median depth by country"
    countries = _countries(df, minimum)
    if not countries:
        return message(f"No country has {minimum} or more events in this selection.", title)
    depth = df[df[c.COUNTRY].isin(countries)].groupby(c.COUNTRY)[c.DEPTH].median().sort_values()
    fig, ax = new_figure()
    bars = ax.barh(depth.index, depth, color=c.BLUE, height=0.6)
    ax.bar_label(bars, fmt="{:,.0f} km", padding=4, color=c.INK, fontsize=10)
    ax.set(title=title, xlabel="Median depth (km)", ylabel="")
    ax.margins(x=0.12)
    ax.grid(axis="y", visible=False)
    return fig


def line_trend(df: pd.DataFrame) -> Figure:
    span = (df[c.DATE].max() - df[c.DATE].min()).days
    freq, unit, window = ("MS", "month", 12) if span > 120 else ("D", "day", 7)
    series = df.set_index(c.DATE)[c.VALUE].resample(freq).size()
    fig, ax = new_figure()
    if len(series) < 2:
        return message("Choose a longer period to see a trend.", f"Earthquakes per {unit}")
    enough = len(series) >= 2 * window
    ax.plot(series.index, series, color="#9dc8f7" if enough else c.BLUE, lw=1.5 if enough else 2,
            label=f"Per {unit}")
    if enough:
        ax.plot(series.index, series.rolling(window).mean(), color="#1757ac", lw=2.2,
                label=f"{window}-{unit} average")
        ax.legend(loc="upper right", ncols=2)
    peak = series.idxmax()
    ax.annotate(f"{peak:%b %Y}: {series.max():,}" if unit == "month" else f"{peak:%d %b}: {series.max():,}",
                (peak, series.max()), xytext=(8, 0), textcoords="offset points", fontsize=10, va="center")
    ax.set(title=f"Earthquakes per {unit}", xlabel="Date (UTC)", ylabel="Earthquakes")
    ax.set_ylim(0, series.max() * 1.18)
    ax.yaxis.set_major_locator(MaxNLocator(6, integer=True))
    return fig


def area_cumulative(df: pd.DataFrame, main_countries: list[str]) -> Figure:
    """Running total, stacked by country. `main_countries` fixes each country's colour."""
    title = "Cumulative earthquakes by country"
    span = (df[c.DATE].max() - df[c.DATE].min()).days
    groups = df[c.COUNTRY].where(df[c.COUNTRY].isin(main_countries), c.OTHER)
    table = (df.assign(group=groups).groupby([pd.Grouper(key=c.DATE, freq="MS" if span > 120 else "D"), "group"])
             .size().unstack(fill_value=0))
    if len(table) < 2:
        return message("Choose a longer period to see a trend.", title)
    table = table.resample("MS" if span > 120 else "D").sum().cumsum()
    colors = {**dict(zip(main_countries, c.CATEGORICAL)), c.OTHER: c.NEUTRAL}
    order = [k for k in colors if k in table]
    fig, ax = new_figure()
    ax.stackplot(table.index, table[order].T, labels=order, colors=[colors[k] for k in order],
                 edgecolor="white", linewidth=0.8)
    handles, names = ax.get_legend_handles_labels()
    ax.legend(handles[::-1], names[::-1], loc="upper left")
    ax.set(title=title, xlabel="Date (UTC)", ylabel="Earthquakes so far")
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.yaxis.set_major_locator(MaxNLocator(6, integer=True))
    ax.margins(x=0)
    return fig


def calendar(df: pd.DataFrame) -> Figure:
    """Earthquakes in every month of every year."""
    dates = df[c.DATE].dt
    years = range(dates.year.min(), dates.year.max() + 1)
    table = pd.crosstab(dates.year, dates.month).reindex(index=years, columns=range(1, 13), fill_value=0)
    fig, ax = new_figure()
    sns.heatmap(table, cmap=COUNT_MAP, vmin=0, annot=True, fmt="d", annot_kws={"size": 9}, linewidths=2,
                linecolor="white", cbar_kws={"label": "Earthquakes"}, ax=ax)
    ax.set_xticklabels(["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0)
    ax.set(title="Activity calendar: earthquakes by month", xlabel="Month", ylabel="Year")
    ax.grid(False)
    ax.tick_params(length=0)
    return fig


def strong_timeline(df: pd.DataFrame, minimum: float = 5.5) -> Figure:
    """Each strong earthquake as a stem, coloured by depth class."""
    title = f"Timeline of strong earthquakes (M{minimum}+)"
    strong = df[df[c.VALUE] >= minimum]
    if strong.empty:
        return message(f"No earthquakes of M{minimum} or more in this selection.", title)
    fig, ax = new_figure()
    base = minimum - 0.1
    ax.vlines(strong[c.DATE], base, strong[c.VALUE], color="#c2d4ea", lw=1.5)
    ax.scatter(strong[c.DATE], strong[c.VALUE], s=60, zorder=3, edgecolors="white", linewidths=1,
               c=strong[c.DEPTH_CLASS].astype(str).map(c.DEPTH_COLORS))
    top = strong.loc[strong[c.VALUE].idxmax()]
    ax.annotate(f"M{top[c.VALUE]:.1f}, {top[c.DATE]:%d %b %Y}", (top[c.DATE], top[c.VALUE]), xytext=(0, 9),
                textcoords="offset points", ha="center", fontsize=10)
    ax.set(title=title, xlabel="Date (UTC)", ylabel=c.label(c.VALUE))
    ax.set_ylim(base, strong[c.VALUE].max() + 0.25)
    ax.margins(x=0.08)
    ax.xaxis.set_major_locator(AutoDateLocator(maxticks=8))
    _depth_legend(ax, _depth_classes(strong), loc="upper center", bbox_to_anchor=(0.5, -0.17), ncols=3,
                  columnspacing=1, handletextpad=0.2)
    return fig


def histogram(df: pd.DataFrame, column: str) -> Figure:
    values = df[column].dropna()
    title = f"Distribution of {c.label(column).lower()}"
    if values.empty:
        return message("No values for this column in the selection.", title)
    fig, ax = new_figure()
    # Magnitudes are recorded in steps of 0.1, so the bins must match those steps
    bins = np.arange(values.min() - 0.05, values.max() + 0.1, 0.1) if column == c.VALUE else min(40, max(5, values.nunique()))
    sns.histplot(x=values, bins=bins, color=c.BLUE, alpha=1, edgecolor="white", linewidth=1, ax=ax)
    ax.axvline(values.median(), color=c.INK_SOFT, lw=1.5, ls=(0, (6, 4)))
    ax.annotate(f"Median {values.median():,.1f}", (values.median(), 1), xycoords=("data", "axes fraction"),
                xytext=(6, -4), textcoords="offset points", va="top", fontsize=10)
    ax.set(title=title, xlabel=c.label(column), ylabel="Earthquakes")
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.margins(y=0.12)
    return fig


def box_depth(df: pd.DataFrame, minimum: int = 5) -> Figure:
    title = "Depth spread and outliers by country"
    order = _countries(df, minimum)
    if not order:
        return message(f"No country has {minimum} or more events in this selection.", title)
    fig, ax = new_figure()
    sns.boxplot(df[df[c.COUNTRY].isin(order)], x=c.DEPTH, y=c.COUNTRY, order=order, color="#84b9f3",
                saturation=1, width=0.55, linecolor="#0e3d7e", linewidth=1.2,
                flierprops={"marker": "o", "ms": 3.5, "mfc": "#0e3d7e", "mec": "none", "alpha": 0.4}, ax=ax)
    ax.set(title=title, xlabel=c.label(c.DEPTH), ylabel="")
    ax.grid(axis="y", visible=False)
    return fig


def violin_magnitude(df: pd.DataFrame, minimum: int = 10) -> Figure:
    title = "Magnitude distribution by depth class"
    counts = df[c.DEPTH_CLASS].value_counts()
    order = [k for k in _depth_classes(df, minimum) if df.loc[df[c.DEPTH_CLASS] == k, c.VALUE].nunique() > 1]
    if not order:
        return message(f"No depth class has {minimum} or more events in this selection.", title)
    data = df[df[c.DEPTH_CLASS].isin(order)].assign(**{c.DEPTH_CLASS: lambda d: d[c.DEPTH_CLASS].astype(str)})
    fig, ax = new_figure()
    sns.violinplot(data, x=c.DEPTH_CLASS, y=c.VALUE, hue=c.DEPTH_CLASS, order=order, hue_order=order,
                   palette=c.DEPTH_COLORS, saturation=1, cut=0, bw_adjust=1.3, width=0.7, inner="quart",
                   linewidth=1, linecolor="white", legend=False, ax=ax)
    for body in ax.collections:
        body.set_edgecolor("face")
    ax.set_xticks(range(len(order)), [f"{k}\n{counts[k]:,} events" for k in order])
    ax.set(title=title, xlabel="", ylabel=c.label(c.VALUE))
    ax.grid(axis="x", visible=False)
    return fig


def scatter(df: pd.DataFrame, x: str, y: str) -> Figure:
    title = f"{c.label(y).split(' (')[0]} against {c.label(x).split(' (')[0].lower()}"
    if x == y:
        return message("Choose two different columns.", title)
    data = df.dropna(subset=[x, y])
    if data.empty:
        return message("No rows have both values in this selection.", title)
    fig, ax = new_figure()
    classes = _depth_classes(data)
    ax.scatter(data[x], data[y], c=data[c.DEPTH_CLASS].astype(str).map(c.DEPTH_COLORS), s=16,
               alpha=0.6, linewidths=0, rasterized=True)
    ax.set(title=title, xlabel=c.label(x), ylabel=c.label(y))
    if y == c.DEPTH:
        ax.invert_yaxis()  # depth increases downwards, as in the ground
    _depth_legend(ax, classes, loc="upper center", bbox_to_anchor=(0.5, -0.17), ncols=3, columnspacing=1,
                  handletextpad=0.2)
    return fig


def bubble_map(df: pd.DataFrame) -> Figure:
    """Epicentres by location. Bubble area grows with magnitude, colour shows depth."""
    data = df.sort_values(c.VALUE)
    area = lambda m: 6 * 4 ** (np.asarray(m, dtype=float) - 4)
    fig, ax = new_figure((7.2, 6))
    ax.scatter(data[c.LON], data[c.LAT], s=area(data[c.VALUE]), alpha=0.55, edgecolors="white", linewidths=0.4,
               c=data[c.DEPTH_CLASS].astype(str).map(c.DEPTH_COLORS), rasterized=True)
    # One degree of longitude is shorter than one of latitude at 30°N
    ax.set_aspect(1 / np.cos(np.radians(data[c.LAT].mean())), adjustable="box")
    ax.set(title="Epicentres by strength and depth", xlabel=c.label(c.LON), ylabel=c.label(c.LAT))
    handles = [Line2D([], [], marker="o", ls="", ms=8, color=c.DEPTH_COLORS[k], label=k) for k in _depth_classes(data)]
    handles += [Line2D([], [], marker="o", ls="", ms=float(np.sqrt(area(m))), mfc="none", mec=c.INK_SOFT,
                       label=f"M{m}") for m in (4, 5, 6)]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncols=3, columnspacing=1.5)
    return fig


def heatmap(df: pd.DataFrame, columns: list[str]) -> Figure:
    title = "Correlation between numeric columns (Spearman)"
    usable = [col for col in columns if df[col].nunique() > 1 and df[col].notna().sum() >= 10]
    if len(usable) < 2:
        return message("At least 10 events are needed for correlations.", title)
    corr = df[usable].corr(method="spearman", min_periods=10)
    corr = corr.rename(index=c.label, columns=c.label)
    side = max(6.0, 0.62 * len(usable) + 2)
    fig, ax = new_figure((side + 1.6, side * 0.82))
    sns.heatmap(corr, mask=np.triu(np.ones_like(corr, dtype=bool), k=1), cmap=CORRELATION_MAP, vmin=-1, vmax=1,
                annot=True, fmt=".2f", annot_kws={"size": 9}, linewidths=2, linecolor="white",
                cbar_kws={"label": "Correlation", "shrink": 0.7}, ax=ax)
    ax.set_title(title)
    ax.grid(False)
    ax.tick_params(length=0)
    ax.set_xticklabels(ax.get_xticklabels(), rotation=40, ha="right", rotation_mode="anchor")
    return fig


def recurrence(df: pd.DataFrame) -> Figure:
    """Gutenberg-Richter plot: how quickly events become rarer as magnitude grows."""
    title = "How often each magnitude is reached or exceeded"
    counts = analysis.cumulative_counts(df[c.VALUE])
    if len(counts) < 3:
        return message("More magnitudes are needed for this chart.", title)
    fig, ax = new_figure()
    ax.scatter(counts.index, counts, s=36, color=c.BLUE, edgecolors="white", linewidths=1, zorder=3,
               label="Observed")
    fit = analysis.fit_gutenberg_richter(df[c.VALUE])
    if fit:
        m = np.array([fit.completeness, counts.index.max()])
        ax.plot(m, 10 ** (fit.a - fit.b * m), color=c.CATEGORICAL[1], lw=2,
                label=f"Fit from M{fit.completeness:.1f}: b = {fit.b:.2f} ± {fit.b_error:.2f}")
    ax.set_yscale("log")
    ax.yaxis.set_major_formatter(THOUSANDS)
    ax.legend(loc="upper right")
    ax.set(title=title, xlabel=c.label(c.VALUE), ylabel="Events at or above (log scale)")
    return fig


def funnel(df: pd.DataFrame) -> Figure:
    levels = [m for m in (4.0, 4.5, 5.0, 5.5, 6.0, 6.5) if (df[c.VALUE] >= m).any()]
    title = "From common to rare: events by minimum magnitude"
    if not levels:
        return message("No events of magnitude 4.0 or more.", title)
    counts = [int((df[c.VALUE] >= m).sum()) for m in levels]
    fig, ax = new_figure()
    ax.barh(range(len(levels)), counts, left=[-n / 2 for n in counts], height=0.7, color=c.BLUE)
    for i, n in enumerate(counts):
        ax.annotate(f"{n:,}  ({n / len(df):.1%})", (n / 2, i), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=10)
    ax.set_yticks(range(len(levels)), [f"M{m:.1f}+" for m in levels])
    ax.invert_yaxis()
    ax.set(title=title, xlabel="Bar width = number of events (share of selection)", ylabel="Minimum magnitude")
    ax.set_xticks([])
    ax.set_xlim(-max(counts) * 0.55, max(counts) * 0.78)
    ax.grid(False)
    ax.spines["bottom"].set_visible(False)
    return fig


def pair_plot(df: pd.DataFrame, columns: list[str], sample: int = 1000) -> Figure:
    """Every pair of columns, with each column's own distribution on the diagonal."""
    data = df[[*columns, c.DEPTH_CLASS]].dropna()
    if len(data) < 10:
        return message("At least 10 events are needed for a pair plot.", "Pair plot")
    data = data.sample(min(sample, len(data)), random_state=0)
    colors = data[c.DEPTH_CLASS].astype(str).map(c.DEPTH_COLORS)
    k = len(columns)
    fig, axes = new_figure((10, 9), nrows=k, ncols=k, sharex="col")
    for i, y in enumerate(columns):
        for j, x in enumerate(columns):
            ax = axes[i, j]
            if i == j:
                ax.hist(data[x], bins=25, color=c.BLUE, edgecolor="white", linewidth=0.5)
            else:
                ax.scatter(data[x], data[y], s=7, c=colors, alpha=0.6, linewidths=0, rasterized=True)
            if i == k - 1:
                ax.set_xlabel(c.label(x))
            if j == 0:
                ax.set_ylabel(c.label(y) if i else "Count (diagonal)")
            else:
                ax.tick_params(labelleft=False)
    handles = [Line2D([], [], marker="o", ls="", ms=8, color=c.DEPTH_COLORS[n], label=n) for n in _depth_classes(data)]
    fig.legend(handles=handles, loc="outside lower center", ncols=3)
    fig.suptitle(f"Pair plot of {len(data):,} events", x=0.01, ha="left", fontweight="bold", fontsize=13)
    return fig


def interactive_map(df: pd.DataFrame) -> pdk.Deck:
    """Zoomable map of epicentres. Circle size shows magnitude, colour shows depth class."""
    rgb = {k: [int(v[i:i + 2], 16) for i in (1, 3, 5)] + [170] for k, v in c.DEPTH_COLORS.items()}
    points = pd.DataFrame({
        "lon": df[c.LON], "lat": df[c.LAT], "radius": 5000 * 2.4 ** (df[c.VALUE] - 4),
        "color": df[c.DEPTH_CLASS].astype(str).map(rgb), "place": df[c.TEXT],
        "mag": df[c.VALUE].map("{:.1f}".format), "depth": df[c.DEPTH].map("{:.0f} km".format),
        "date": df[c.DATE].dt.strftime("%d %b %Y"),
    }).sort_values("radius")
    layer = pdk.Layer("ScatterplotLayer", points, get_position="[lon, lat]", get_radius="radius",
                      get_fill_color="color", radius_min_pixels=2, pickable=True, auto_highlight=True)
    return pdk.Deck(
        layers=[layer], map_style="light",
        initial_view_state=pdk.ViewState(latitude=31.5, longitude=70.5, zoom=3.9, pitch=0),
        tooltip={"html": "<b>M{mag}</b> {place}<br>{date}, depth {depth}"},
    )

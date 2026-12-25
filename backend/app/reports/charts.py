"""Static report figures (white page).

Colors are the validated light-mode categorical slots, assigned by entity so a
strategy or variant keeps its color in every figure.  Each figure sits next to a
table with the same numbers.
"""

from __future__ import annotations

import io
from collections.abc import Sequence

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator

SERIES = ("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647")
STRATEGY_COLORS = {"random": SERIES[0], "active": SERIES[1], "passive": SERIES[2]}
INK, MUTED, GRID, AXIS = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def _figure(width: float = 6.4, height: float = 2.8, panels: int = 1) -> tuple[Figure, list]:
    figure = Figure(figsize=(width, height), dpi=200)
    FigureCanvasAgg(figure)
    axes = [figure.add_subplot(1, panels, i + 1) for i in range(panels)]
    for axis in axes:
        axis.grid(True, color=GRID, linewidth=0.6)
        axis.set_axisbelow(True)
        for side in ("top", "right"):
            axis.spines[side].set_visible(False)
        for side in ("left", "bottom"):
            axis.spines[side].set_color(AXIS)
            axis.spines[side].set_linewidth(0.8)
        axis.tick_params(colors=MUTED, labelsize=7, length=0)
    return figure, axes


def _finish(figure: Figure) -> bytes:
    figure.tight_layout()
    buffer = io.BytesIO()
    figure.savefig(buffer, format="png")
    return buffer.getvalue()


def _labels(axis, x: str, y: str, title: str = "") -> None:
    axis.set_xlabel(x, color=MUTED, fontsize=7.5)
    axis.set_ylabel(y, color=MUTED, fontsize=7.5)
    if title:
        axis.set_title(title, color=INK, fontsize=8.5, loc="left")


def _threshold(axis, value: float, label: str) -> None:
    axis.axhline(value, color=MUTED, linewidth=1.0, linestyle=(0, (6, 4)))
    axis.annotate(
        label, (1.0, value), xycoords=("axes fraction", "data"), ha="right", va="bottom", fontsize=6.5, color=MUTED
    )


def learning_curve(n_data: Sequence[int], nrmse: Sequence[float], threshold: float) -> bytes:
    figure, (axis,) = _figure()
    axis.plot(n_data, nrmse, color=SERIES[0], linewidth=1.6, marker="o", markersize=4.5, markeredgecolor="white")
    axis.set_yscale("log")
    _threshold(axis, threshold, f"recovery threshold {threshold}")
    _labels(axis, "observations used", "out-of-range error (normalised RMSE)")
    return _finish(figure)


def parity(observed: Sequence[float], predicted: Sequence[float], title: str) -> bytes:
    figure, (axis,) = _figure(width=3.4, height=3.2)
    low, high = min(*observed, *predicted), max(*observed, *predicted)
    axis.plot([low, high], [low, high], color=MUTED, linewidth=1.0, linestyle=(0, (6, 4)))
    axis.scatter(observed, predicted, s=14, color=SERIES[0], edgecolors="white", linewidths=0.6)
    axis.annotate("perfect prediction", (high, high), ha="right", va="bottom", fontsize=6.5, color=MUTED)
    _labels(axis, "true change", "predicted change", title)
    return _finish(figure)


def strategy_curves(curves: list[dict], threshold: float) -> bytes:
    """One panel per method; one line per selection strategy (median and quartiles)."""
    methods = list(dict.fromkeys(c["method"] for c in curves))
    figure, axes = _figure(width=6.6, height=2.6, panels=len(methods))
    for axis, method in zip(axes, methods, strict=True):
        for curve in (c for c in curves if c["method"] == method):
            color = STRATEGY_COLORS[curve["strategy"]]
            x = curve["n_data"]
            median = [p["median"] for p in curve["ood_nrmse"]]
            axis.fill_between(
                x,
                [p["q1"] for p in curve["ood_nrmse"]],
                [p["q3"] for p in curve["ood_nrmse"]],
                color=color,
                alpha=0.1,
                linewidth=0,
            )
            axis.plot(x, median, color=color, linewidth=1.6, label=curve["strategy"])
            axis.annotate(
                curve["strategy"],
                (x[-1], median[-1]),
                xytext=(3, 0),
                textcoords="offset points",
                fontsize=6.5,
                color=INK,
                va="center",
            )
        axis.set_yscale("log")
        axis.margins(x=0.14)
        axis.xaxis.set_major_locator(MaxNLocator(4, integer=True))
        _threshold(axis, threshold, "")
        _labels(axis, "observations", "out-of-range error" if axis is axes[0] else "", method)
    axes[-1].legend(frameon=False, fontsize=6.5, labelcolor=INK)
    return _finish(figure)


def time_series(series: list[tuple[str, Sequence[float], Sequence[float]]], y_label: str) -> bytes:
    """Lines over simulation time, one per named entity, labelled at their ends."""
    figure, (axis,) = _figure(width=6.4, height=2.4)
    for i, (name, x, y) in enumerate(series):
        axis.plot(x, y, color=SERIES[i % len(SERIES)], linewidth=1.6, label=name)
        if len(series) > 1 and len(x):
            axis.annotate(
                name, (x[-1], y[-1]), xytext=(3, 0), textcoords="offset points", fontsize=6.5, color=INK, va="center"
            )
    if len(series) > 1:
        axis.legend(frameon=False, fontsize=6.5, labelcolor=INK)
        axis.margins(x=0.12)
    _labels(axis, "tick", y_label)
    return _finish(figure)

"""Summaries across repeated discovery runs (shared by the app and the benchmark script)."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from typing import Any

import numpy as np

FINAL_METRICS = (
    "ood_rmse",
    "ood_nrmse",
    "id_rmse",
    "rollout_rmse",
    "term_f1",
    "coefficient_error",
    "variable_f1",
    "complexity",
    "calibration_error",
    "compute_seconds",
)
CURVE_METRICS = ("id_rmse", "ood_rmse", "ood_nrmse", "term_f1")
# Runs that differ only in these keys are directly comparable.
GROUP_KEYS = ("problem", "method", "strategy", "noise", "samples", "ablation")


def run_record(config: Any, result: dict[str, Any], ablation: str = "none") -> dict[str, Any]:
    """The compact, comparable description of one finished discovery run."""
    final = result["final"]
    curve = [
        {"round": r["round"], "n_data": r["n_data"], "recovered": r["evaluation"]["recovered"]}
        | {k: r["evaluation"][k] for k in CURVE_METRICS}
        for r in result["rounds"]
    ]
    return {
        "problem": config.problem,
        "method": config.method,
        "strategy": config.strategy,
        "seed": config.seed,
        "rounds": config.rounds,
        "samples": config.samples,
        "noise": config.noise,
        "ablation": ablation,
        "final": {k: final.get(k) for k in FINAL_METRICS} | {"recovered": final["recovered"]},
        "curve": curve,
        "expression": result["candidates"][0]["expression"],
    }


def _spread(values: Iterable[float | None]) -> dict[str, float | int | None]:
    data = np.array([v for v in values if v is not None and np.isfinite(v)], dtype=float)
    if data.size == 0:
        return {"n": 0, "mean": None, "std": None, "median": None, "q1": None, "q3": None}
    return {
        "n": int(data.size),
        "mean": float(data.mean()),
        "std": float(data.std(ddof=1)) if data.size > 1 else 0.0,
        "median": float(np.median(data)),
        "q1": float(np.percentile(data, 25)),
        "q3": float(np.percentile(data, 75)),
    }


def samples_to_recovery(record: dict[str, Any]) -> int | None:
    """Observations used when the leading hypothesis first became, and stayed, accurate."""
    curve = record["curve"]
    for i, point in enumerate(curve):
        if all(p["recovered"] for p in curve[i:]):
            return int(point["n_data"])
    return None


def summarise(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Per-configuration summaries, learning curves and paired active-vs-random comparisons."""
    groups: dict[tuple, list[dict[str, Any]]] = defaultdict(list)
    for r in records:
        groups[tuple(r[k] for k in GROUP_KEYS)].append(r)

    summary, curves = [], []
    for key, members in groups.items():
        label = dict(zip(GROUP_KEYS, key, strict=True))
        needed = [samples_to_recovery(m) for m in members]
        summary.append(
            {
                **label,
                "runs": len(members),
                "metrics": {k: _spread(m["final"].get(k) for m in members) for k in FINAL_METRICS},
                "recovered_fraction": float(np.mean([m["final"]["recovered"] for m in members])),
                "stably_recovered_runs": sum(n is not None for n in needed),
                "samples_to_recovery": _spread(needed),
            }
        )
        length = min(len(m["curve"]) for m in members)
        curves.append(
            {
                **label,
                "n_data": [members[0]["curve"][i]["n_data"] for i in range(length)],
                **{k: [_spread(m["curve"][i][k] for m in members) for i in range(length)] for k in CURVE_METRICS},
                "recovered_fraction": [
                    float(np.mean([m["curve"][i]["recovered"] for m in members])) for i in range(length)
                ],
            }
        )
    return {"summary": summary, "curves": curves, "comparisons": paired_comparisons(records)}


def paired_comparisons(records: list[dict[str, Any]], metric: str = "ood_rmse") -> list[dict[str, Any]]:
    """Active against random selection on the same problem, method, settings and seed."""
    keys = [k for k in GROUP_KEYS if k != "strategy"]
    pairs: dict[tuple, dict[int, dict[str, dict[str, Any]]]] = defaultdict(lambda: defaultdict(dict))
    for r in records:
        pairs[tuple(r[k] for k in keys)][r["seed"]][r["strategy"]] = r

    out = []
    for key, seeds in pairs.items():
        matched = [s for s in seeds.values() if "active" in s and "random" in s]
        if not matched:
            continue

        # Area under the learning curve (log error) rewards reaching a good law early.
        def area(record: dict[str, Any]) -> float:
            return float(np.mean([np.log10(max(p[metric], 1e-6)) for p in record["curve"]]))

        final_ratio = np.array(
            [
                np.log10(max(s["active"]["final"][metric], 1e-9) / max(s["random"]["final"][metric], 1e-9))
                for s in matched
            ]
        )
        area_difference = np.array([area(s["active"]) - area(s["random"]) for s in matched])

        def p_value(differences: np.ndarray) -> float | None:
            if differences.size < 6 or np.allclose(differences, 0.0):
                return None  # too few pairs for a signed-rank test to mean anything
            from scipy.stats import wilcoxon  # slow to import, rarely needed

            return float(wilcoxon(differences).pvalue)

        out.append(
            {
                **dict(zip(keys, key, strict=True)),
                "metric": metric,
                "pairs": len(matched),
                "active_wins_final": int((final_ratio < 0).sum()),
                "median_log10_ratio_final": float(np.median(final_ratio)),
                "p_final": p_value(final_ratio),
                "active_wins_curve": int((area_difference < 0).sum()),
                "median_log10_difference_curve": float(np.median(area_difference)),
                "p_curve": p_value(area_difference),
            }
        )
    return out

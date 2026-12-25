"""Turns a recorded result into report sections.

Every statement is either fixed text about the method or a number read from the
record.  Anything that was not measured is reported as not measured.
"""

from __future__ import annotations

import json
import platform
from dataclasses import dataclass, field
from importlib import metadata
from typing import Any

from ..evaluation.metrics import RECOVERY_THRESHOLD
from ..scientist.catalog import METHODS, STRATEGIES
from ..scientist.problems import law_overrides, make_problem
from . import charts

RESEARCH_QUESTION = (
    "Can an uncertainty-aware neural-symbolic scientist discover the underlying rules of emergent "
    "artificial life, predict its behaviour, and generalise its discoveries to previously unseen "
    "environmental conditions?"
)
HYPOTHESIS = (
    "Uncertainty-guided active experiment selection improves the recovery and generalisation of hidden "
    "artificial-life dynamics compared with random experiment selection under limited and noisy observations."
)
SCOPE = (
    "All data come from a simulator whose rules were written for this project. The results say something "
    "about the discovery methods on these rules, and nothing about real biology or physics."
)
LIMITATIONS = [
    SCOPE,
    "The hidden laws are low-dimensional algebraic functions of variables the Scientist is given. There are no "
    "unobserved variables, delays or confounders.",
    "The hybrid and symbolic methods search saturating and exponential forms that are common in ecology. That "
    "inductive bias suits these laws and would not suit every system.",
    "Measurement noise is independent Gaussian noise added by the instrument.",
    "Ensembles are small (CPU budget), so predictive uncertainty is approximate.",
]
METRIC_NOTES = [
    "ID error: RMSE against the noiseless law on fresh experiments from the training ranges.",
    "Out-of-range (OOD) error: the same on experiments outside the training ranges; normalised by the spread "
    f"of the true values. Below {RECOVERY_THRESHOLD} counts as recovered.",
    "Term F1: agreement between the terms of the discovered expression and the terms of the true law.",
    "Coefficient error: relative error of the recovered coefficients for symbolic models.",
    "Calibration error: mean gap between nominal and observed coverage of the 50/80/90/95% intervals.",
    "Rollout error: error after integrating the discovered law forward alongside the simulator.",
]


@dataclass
class Section:
    title: str
    blocks: list[tuple] = field(default_factory=list)

    def text(self, value: str) -> Section:
        self.blocks.append(("text", value))
        return self

    def bullets(self, items: list[str]) -> Section:
        self.blocks.append(("bullets", items))
        return self

    def table(self, headers: list[str], rows: list[list[Any]]) -> Section:
        self.blocks.append(("table", headers, [[fmt(c) for c in row] for row in rows]))
        return self

    def figure(self, png: bytes, caption: str) -> Section:
        self.blocks.append(("figure", png, caption))
        return self

    def code(self, value: str) -> Section:
        self.blocks.append(("code", value))
        return self


def fmt(value: Any) -> str:
    if value is None:
        return "n/a"
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, float):
        return "0" if value == 0 else f"{value:.4g}"
    return str(value)


def pretty(expression: str) -> str:
    return expression.replace("**", "^")


def environment() -> str:
    versions = []
    for name in ("numpy", "scipy", "torch", "pysindy", "sympy"):
        try:
            versions.append(f"{name} {metadata.version(name)}")
        except metadata.PackageNotFoundError:
            versions.append(f"{name} (not installed)")
    return f"Python {platform.python_version()} on {platform.system()}; " + ", ".join(versions)


def _reproducibility(config: dict[str, Any], how: str) -> Section:
    return (
        Section("Reproducibility")
        .text(f"{how} Seeds fix the simulator, the experiment pool, the measurement noise and model initialisation.")
        .code(json.dumps(config, indent=1))
        .text(f"Report generated with {environment()}.")
    )


def _conditions(condition: dict[str, float]) -> str:
    return ", ".join(f"{k}={fmt(v)}" for k, v in condition.items()) or "none (observation only)"


# ------------------------------------------------------------------------ discovery run


def run_sections(record: dict[str, Any]) -> list[Section]:
    config, result = record["config"], record["result"] or {}
    problem = make_problem(config["problem"], law_overrides(config.get("laws")))
    rounds = result.get("rounds", [])
    out = [
        Section("Research question").text(RESEARCH_QUESTION),
        Section("Hypothesis under test")
        .text(HYPOTHESIS)
        .text(
            "A single run cannot test this comparison; it needs several seeds (see experiment reports). This "
            f"report shows one attempt to recover {problem.title.lower()}."
        ),
    ]
    setup = Section("Experimental setup").text(f"{problem.title}. {problem.summary}")
    setup.table(["Variable", "Meaning"], [[v.name, v.label] for v in problem.variables])
    setup.table(
        ["Controllable factor", "Training range", "Out-of-range test"],
        [
            [f.label or k, f"{f.low} to {f.high}", f"{f.ood_low} to {f.ood_high}" if f.ood_low is not None else "same"]
            for k, f in problem.factors.items()
        ],
    )
    setup.table(
        ["Setting", "Value"],
        [
            ["selection strategy", f"{config['strategy']}: {STRATEGIES[config['strategy']]}"],
            ["rounds x observations", f"{config['rounds']} x {config['samples']}"],
            ["measurement noise", f"{config['noise']:.0%} of each quantity's spread"],
            ["experiment pool", config["pool_size"]],
            ["seed", config["seed"]],
            [
                "changed law coefficients",
                _conditions(dict(config.get("laws") or {})) if config.get("laws") else "none (defaults)",
            ],
        ],
    )
    out.append(setup)

    data = Section("Dataset").text(
        f"{rounds[-1]['n_data'] if rounds else 0} noisy observations were collected. Test sets: 24 fresh "
        "experiments inside the training ranges and 24 outside them, scored against the noiseless law."
    )
    data.table(
        ["Round", "Source", "Conditions", "Expected information gain"],
        [
            [r["round"], r["experiment"]["kind"], _conditions(r["experiment"]["condition"]), r["experiment"]["gain"]]
            for r in rounds
        ],
    )
    out.append(data)
    ablations = [name for name in ("neural", "motifs", "genetic") if not config.get(name, True)]
    out.append(
        Section("Model configuration")
        .text(METHODS[config["method"]])
        .text("The reported hypothesis is the simplest candidate within 6 BIC units of the best one.")
    )
    out.append(Section("Baselines").text("This report covers one method. Experiment reports compare methods."))
    out.append(Section("Evaluation metrics").bullets(METRIC_NOTES))

    results = Section("Results")
    if record["status"] != "done":
        results.text(f"The run ended with status '{record['status']}'; results are partial.")
    if result.get("final"):
        final = result["final"]
        results.table(
            ["Metric", "Value"],
            [
                [k.replace("_", " "), final.get(k)]
                for k in (
                    "ood_nrmse",
                    "ood_rmse",
                    "id_rmse",
                    "rollout_rmse",
                    "term_f1",
                    "coefficient_error",
                    "variable_f1",
                    "calibration_error",
                    "complexity",
                    "recovered",
                    "compute_seconds",
                )
            ],
        )
        results.text(f"True law: {pretty(str(problem.truth_expr))}")
        results.table(
            ["Candidate hypothesis", "Weight", "Train RMSE", "BIC", "Complexity"],
            [
                [pretty(c["expression"]), c["weight"], c["rmse"], c["bic"], c["complexity"]]
                for c in result["candidates"]
            ],
        )
        results.figure(
            charts.learning_curve(
                [r["n_data"] for r in rounds], [r["evaluation"]["ood_nrmse"] for r in rounds], RECOVERY_THRESHOLD
            ),
            "Out-of-range error of the leading hypothesis after each round (log scale).",
        )
    if result.get("predictions"):
        ood = result["predictions"]["ood"]
        results.figure(
            charts.parity(ood["observed"], ood["predicted"], "Out-of-range test"),
            "Leading hypothesis against the true values on out-of-range experiments.",
        )
    if result.get("coefficients"):
        results.table(
            ["Term", "Coefficient", "95% low", "95% high"],
            [[c["term"], c["value"], c["low"], c["high"]] for c in result["coefficients"]],
        )
    if result.get("retired"):
        results.text("Hypotheses that were refuted by a later experiment:")
        results.table(
            ["Round", "Expression", "Reason"],
            [[h["round"], pretty(h["expression"]), h["reason"]] for h in result["retired"]],
        )
    out.append(results)
    out.append(Section("Limitations").bullets(LIMITATIONS))
    out.append(
        Section("Ablation analysis").text(
            f"This run disabled: {', '.join(ablations)}."
            if ablations
            else "No component was disabled in this run, so it measures no ablation."
        )
    )
    out.append(_reproducibility(config, "Start a discovery run with this configuration (POST /api/scientist/runs)."))
    return out


# ------------------------------------------------------------------------ experiment batch


def experiment_sections(record: dict[str, Any]) -> list[Section]:
    config, result = record["config"], record["result"] or {}
    problem = make_problem(config["problem"], law_overrides(config.get("laws")))
    runs, summary = result.get("runs", []), result.get("summary", [])
    out = [
        Section("Research question").text(RESEARCH_QUESTION),
        Section("Hypothesis").text(HYPOTHESIS),
        Section("Experimental setup")
        .text(f"{problem.title}. {problem.summary}")
        .table(
            ["Setting", "Value"],
            [
                ["methods", ", ".join(config["methods"])],
                ["strategies", ", ".join(config["strategies"])],
                ["seeds", ", ".join(map(str, config["seeds"]))],
                ["rounds x observations", f"{config['rounds']} x {config['samples']}"],
                ["measurement noise", f"{config['noise']:.0%}"],
                ["experiment pool", config["pool_size"]],
                ["runs completed", f"{len(runs)} of {result.get('planned_runs', len(runs))}"],
            ],
        ),
        Section("Dataset").text(
            "Every configuration with the same seed draws from the same experiment pool with the same "
            "measurement noise, so strategies are compared on equal terms. Test sets use the noiseless law."
        ),
        Section("Model configuration").bullets([METHODS[m] for m in config["methods"]]),
        Section("Baselines").text(
            "Random selection is the baseline for active selection. SINDy, symbolic regression and neural "
            "dynamics are the baselines for the hybrid, where included."
        ),
        Section("Evaluation metrics").bullets(METRIC_NOTES),
    ]
    results = Section("Results")
    if record["status"] != "done":
        results.text(f"The experiment ended with status '{record['status']}'; results are partial.")
    if summary:
        results.table(
            [
                "Method",
                "Strategy",
                "Runs",
                "OOD error (median)",
                "ID RMSE (mean)",
                "Term F1 (mean)",
                "Recovered",
                "Observations to recover (median)",
            ],
            [
                [
                    s["method"],
                    s["strategy"],
                    s["runs"],
                    s["metrics"]["ood_nrmse"]["median"],
                    s["metrics"]["id_rmse"]["mean"],
                    s["metrics"]["term_f1"]["mean"],
                    f"{s['recovered_fraction']:.0%}",
                    s["samples_to_recovery"]["median"],
                ]
                for s in summary
            ],
        )
        results.figure(
            charts.strategy_curves(result["curves"], RECOVERY_THRESHOLD),
            "Median out-of-range error (band: quartiles) against observations; dashed line: recovery threshold.",
        )
    if result.get("comparisons"):
        results.text("Paired comparison of active and random selection (negative log ratio favours active):")
        results.table(
            [
                "Method",
                "Pairs",
                "Active wins (final)",
                "Median log10 ratio",
                "p (final)",
                "Active wins (curve)",
                "p (curve)",
            ],
            [
                [
                    c["method"],
                    c["pairs"],
                    c["active_wins_final"],
                    c["median_log10_ratio_final"],
                    c["p_final"],
                    c["active_wins_curve"],
                    c["p_curve"],
                ]
                for c in result["comparisons"]
            ],
        )
        results.text("p-values are Wilcoxon signed-rank and are omitted below six pairs.")
    if runs:
        results.table(
            ["Method", "Strategy", "Seed", "OOD error", "Recovered", "Final expression"],
            [
                [
                    r["method"],
                    r["strategy"],
                    r["seed"],
                    r["final"]["ood_nrmse"],
                    r["final"]["recovered"],
                    pretty(r["expression"]),
                ]
                for r in runs
            ],
        )
    out.append(results)
    seeds = len(config["seeds"])
    out.append(
        Section("Limitations").bullets(
            [*LIMITATIONS, f"{seeds} seed(s): {'too few for strong conclusions' if seeds < 6 else 'a modest sample'}."]
        )
    )
    off = [name for name in ("neural", "motifs", "genetic") if not config.get(name, True)]
    out.append(
        Section("Ablation analysis").text(
            f"All runs here disabled: {', '.join(off)}. Compare with an experiment that keeps them."
            if off
            else "No component was disabled, so this experiment measures no ablation."
        )
    )
    out.append(_reproducibility(config, "Start an experiment with this configuration (POST /api/experiments)."))
    return out


# ------------------------------------------------------------------------ multiverse trial


def trial_sections(record: dict[str, Any]) -> list[Section]:
    config, result = record["config"], record["result"] or {}
    variants = [v for v in result.get("variants", []) if v.get("metrics")]
    out = [
        Section("Research question").text("How do changes to the rules of a universe change what evolves in it?"),
        Section("Experimental setup")
        .text(f"Preset '{config['preset']}', {config['ticks']} ticks, seeds {', '.join(map(str, config['seeds']))}.")
        .table(
            ["Variant", "Changed rules"],
            [[v["label"], _conditions(v["changes"]) if v["changes"] else "none"] for v in config["variants"]],
        ),
        Section("Evaluation metrics").text(
            "Averages over the second half of each run, except final counts. Regeneration success: the share of "
            "deliberately wounded organisms that regrew 90% of their mass within 150 ticks."
        ),
    ]
    results = Section("Results").text(
        f"{result.get('completed_universes', 0)} of {result.get('planned_universes', 0)} universes completed."
    )
    if variants:
        keys = list(variants[0]["metrics"])
        results.table(
            ["Metric", *[v["label"] for v in variants]],
            [
                [
                    k.replace("_", " "),
                    *[
                        "n/a"
                        if v["metrics"][k]["mean"] is None
                        else f"{fmt(v['metrics'][k]['mean'])} ± {fmt(v['metrics'][k]['std'])}"
                        for v in variants
                    ],
                ]
                for k in keys
            ],
        )
        results.table(["Variant", "Universes that went extinct"], [[v["label"], v["extinctions"]] for v in variants])
        for key, label in (
            ("population", "organisms"),
            ("species", "living species"),
            ("morph_diversity", "morphological diversity"),
        ):
            results.figure(
                charts.time_series([(v["label"], v["steps"], v["series"][key]["mean"]) for v in variants], label),
                f"Mean {label} across seeds.",
            )
    out.append(results)
    out.append(
        Section("Limitations").bullets(
            [
                SCOPE,
                f"{len(config['seeds'])} seed(s) per variant; differences smaller than the spread between "
                "seeds are not evidence of an effect.",
                "Variants share initial conditions but not later random events.",
            ]
        )
    )
    out.append(_reproducibility(config, "Start a trial with this configuration (POST /api/multiverse/trials)."))
    return out


# ------------------------------------------------------------------------ one universe


def universe_sections(record: dict[str, Any]) -> list[Section]:
    history, totals = record["history"], record["totals"]
    steps = history["step"]
    setup = Section("Experimental setup").text(
        f"Universe '{record['universe']['name']}' (preset {record['universe']['preset']}, seed "
        f"{record['params']['seed']}), observed for {record['universe']['step']} ticks."
    )
    if record["actions"]:
        setup.table(
            ["Tick", "Action", "Details"],
            [
                [a["tick"], a["action"], _conditions({k: v for k, v in a.items() if k not in ("tick", "action")})]
                for a in record["actions"]
            ],
        )
    else:
        setup.text("No interventions or rule changes were applied.")
    results = Section("Observations").table(["Total", "Count"], [[k.replace("_", " "), v] for k, v in totals.items()])
    for key, label in (
        ("population", "organisms"),
        ("species", "living species"),
        ("mean_energy", "mean stored energy"),
        ("morph_diversity", "morphological diversity"),
    ):
        results.figure(charts.time_series([(label, steps, history[key])], label), f"{label.capitalize()} over time.")
    results.table(
        ["Species", "Founded", "Extinct", "Peak", "Now"],
        [
            [s["name"], s["founded"], s["extinct_at"], s["peak"], s["count"]]
            for s in sorted(record["species"], key=lambda s: -s["peak"])[:20]
        ],
    )
    return [
        setup,
        results,
        Section("Limitations").bullets([SCOPE, "One universe with one seed: an observation, not an experiment."]),
        _reproducibility(
            {"params": record["params"], "actions": record["actions"]},
            "Recreate the universe from these parameters and apply the actions at the listed ticks.",
        ),
    ]


SECTIONS = {
    "run": run_sections,
    "experiment": experiment_sections,
    "trial": trial_sections,
    "universe": universe_sections,
}

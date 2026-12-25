"""The discovery loop: test the current hypothesis on a new experiment, then revise it.

Strategies
    passive  observe the undisturbed universe (no interventions)
    random   run experiments drawn uniformly from the pool
    active   run the experiment with the highest expected information gain

All three receive the same number of observations.  Random and active share the
pool, the noise and the two opening experiments.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import asdict
from typing import Any

import numpy as np
import sympy as sp
import torch
from threadpoolctl import threadpool_limits

from ..evaluation import metrics
from .config import OPENING, RunConfig
from .experiment_design import Observer, build_pool, passive_data, select_experiment, test_sets
from .expressions import SparseModel
from .learners import Candidate, Fit, latex_names, make_learner, symbols_for
from .neural_dynamics.ensemble import NeuralEnsemble
from .problems import Problem, make_problem
from .symbolic_discovery.genetic import GeneticModel


def describe_candidate(candidate: Candidate, problem: Problem) -> dict[str, Any]:
    """JSON-ready description of one hypothesis."""
    model = candidate.model
    out: dict[str, Any] = {
        "source": candidate.source,
        "rmse": candidate.rmse,
        "bic": candidate.bic,
        "complexity": candidate.complexity,
        "weight": candidate.weight,
    }
    target = problem.target.latex
    if isinstance(model, NeuralEnsemble):
        out["expression"] = f"neural ensemble ({model.members} networks, {model.complexity} weights each)"
        out["latex"] = rf"{target} = f_\theta(\ldots)"
        return out
    expr = model.expression(symbols_for(problem))
    out["expression"] = str(expr)
    out["latex"] = f"{target} = {sp.latex(expr, symbol_names=latex_names(problem))}"
    return out


class DiscoveryRun:
    def __init__(self, config: RunConfig) -> None:
        config.validate()
        self.config = config
        self.problem = make_problem(config.problem, config.laws)

    def execute(
        self,
        progress: Callable[[dict[str, Any]], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
        *,
        detailed: bool = True,
    ) -> dict[str, Any]:
        """Run the discovery loop and return a JSON-ready result."""
        # The matrices here are tiny; multi-threaded BLAS and torch only contend with each other.
        torch.set_num_threads(1)
        with threadpool_limits(limits=1, user_api="blas"):
            return self._execute(progress, cancelled, detailed)

    def _execute(
        self,
        progress: Callable[[dict[str, Any]], None] | None,
        cancelled: Callable[[], bool] | None,
        detailed: bool,
    ) -> dict[str, Any]:
        cfg, problem = self.config, self.problem
        started = time.perf_counter()
        pool = build_pool(cfg.problem, cfg.seed, cfg.pool_size, cfg.laws)
        observer = Observer(cfg.problem, cfg.seed, cfg.noise, pool)
        tests = test_sets(cfg.problem, cfg.seed, cfg.laws)
        noisy_id = observer.measure(*tests["id"], stream=10_001)
        inputs = [observer.run(e, cfg.samples)[0] for e in pool]  # inputs only, for acquisition
        passive = passive_data(cfg.problem, cfg.seed, cfg.laws) if cfg.strategy == "passive" else None

        options = {"neural": cfg.neural, "motifs": cfg.motifs, "genetic": cfg.genetic}
        learner = make_learner(cfg.method, problem, cfg.seed, **(options if cfg.method == "hybrid" else {}))
        chooser = np.random.default_rng([cfg.seed, 55])
        opening = chooser.permutation(len(pool))[: cfg.rounds]

        x_data: list[np.ndarray] = []
        y_data: list[np.ndarray] = []
        used: set[int] = set()
        fit: Fit | None = None
        rounds: list[dict[str, Any]] = []
        retired: list[dict[str, Any]] = []

        for r in range(cfg.rounds):
            if cancelled and cancelled():
                break
            record: dict[str, Any] = {"round": r + 1}
            if passive is not None:
                rows = np.random.default_rng([cfg.seed, r, 66]).choice(passive[0].shape[0], cfg.samples, replace=False)
                new_x, new_y = observer.measure(passive[0][rows], passive[1][rows], stream=20_000 + r)
                record["experiment"] = {"kind": "observation", "condition": {}, "gain": None}
            else:
                gain = None
                if cfg.strategy == "random" or r < OPENING or fit is None:
                    index = int(opening[r])
                else:
                    index, scores = select_experiment(fit.predictive, inputs, used, fit.noise_var)
                    gain = float(scores[index])
                if index in used:  # the opening order may collide with an earlier active pick
                    index = next(int(i) for i in chooser.permutation(len(pool)) if int(i) not in used)
                used.add(index)
                new_x, new_y = observer.run(pool[index], cfg.samples)
                record["experiment"] = {
                    "kind": "intervention",
                    "id": index,
                    "condition": pool[index].condition,
                    "gain": gain,
                }

            previous = fit.leader if fit else None
            if previous is not None:  # test before learning from the new data
                error = metrics.rmse(previous.model.predict(new_x), new_y)
                record["prior_test"] = {"rmse": error, "surprise": error / max(previous.rmse, 1e-12)}

            x_data.append(new_x)
            y_data.append(new_y)
            x, y = np.concatenate(x_data), np.concatenate(y_data)
            fit = learner.fit(x, y)

            described = describe_candidate(fit.leader, problem)
            if previous is not None:
                before = describe_candidate(previous, problem)
                if before["expression"] != described["expression"] and record["prior_test"]["surprise"] > 2.0:
                    retired.append(
                        {
                            **before,
                            "round": r,
                            "reason": (
                                f"refuted by experiment {r + 1}: error {record['prior_test']['surprise']:.1f}x "
                                "its fitted error"
                            ),
                        }
                    )
            record["n_data"] = int(y.size)
            record["leader"] = described
            record["evaluation"] = self._evaluate(fit, tests, noisy_id)
            record["seconds"] = time.perf_counter() - started
            rounds.append(record)
            if progress:
                progress(
                    {
                        "round": r + 1,
                        "rounds": rounds,
                        "candidates": [describe_candidate(c, problem) for c in fit.candidates[:8]],
                        "retired": retired[-12:],
                    }
                )

        if fit is None:
            return {"config": asdict(cfg), "rounds": [], "cancelled": True}

        result: dict[str, Any] = {
            "config": asdict(cfg),
            "rounds": rounds,
            "candidates": [describe_candidate(c, problem) for c in fit.candidates[:8]],
            "retired": retired[-12:],
            "cancelled": len(rounds) < cfg.rounds,
        }
        final = dict(rounds[-1]["evaluation"])
        final["rollout_rmse"] = problem.rollout(fit.predict, cfg.seed)
        final["compute_seconds"] = time.perf_counter() - started
        result["final"] = final
        if detailed:
            result.update(self._details(fit, tests, noisy_id, np.concatenate(x_data), np.concatenate(y_data)))
        return result

    # ------------------------------------------------------------------ evaluation (uses ground truth)

    def _evaluate(self, fit: Fit, tests, noisy_id) -> dict[str, Any]:
        problem = self.problem
        (x_id, y_id), (x_ood, y_ood) = tests["id"], tests["ood"]
        model = fit.leader.model
        ood_rmse = metrics.rmse(model.predict(x_ood), y_ood)
        out: dict[str, Any] = {
            "train_rmse": fit.leader.rmse,
            "id_rmse": metrics.rmse(model.predict(x_id), y_id),
            "ood_rmse": ood_rmse,
            "ood_nrmse": ood_rmse / max(float(np.std(y_ood)), 1e-12),
            "complexity": fit.leader.complexity,
        }
        out["recovered"] = bool(out["ood_nrmse"] < metrics.RECOVERY_THRESHOLD)

        probe = np.concatenate([x_id, x_ood])
        found = metrics.variable_dependence(model.predict, probe)
        true = metrics.variable_dependence(problem.truth, probe)
        out["variable_f1"] = metrics.f1({i for i, f in enumerate(found) if f}, {i for i, t in enumerate(true) if t})[2]

        names = problem.names
        signatures: set[str] | None = None
        out["coefficient_error"] = None
        if isinstance(model, SparseModel):
            pruned = model.pruned(probe, float(np.std(y_id)))
            signatures = set(pruned.signatures(names))
            out["coefficient_error"] = metrics.coefficient_error(
                metrics.canonical_coefficients(pruned, names), problem.truth_terms
            )
        elif isinstance(model, GeneticModel):
            signatures = metrics.sympy_signatures(model.expression(symbols_for(problem), digits=6), names)
        if signatures is None:
            out["term_precision"] = out["term_recall"] = out["term_f1"] = None
        else:
            precision, recall, score = metrics.f1(signatures, set(problem.truth_terms))
            out.update(term_precision=precision, term_recall=recall, term_f1=score)

        mean, variance = fit.predictive(noisy_id[0])
        cover = metrics.coverage(mean, variance, fit.noise_var, noisy_id[1])
        out["coverage"] = cover
        out["calibration_error"] = metrics.calibration_error(cover)
        return out

    def _details(self, fit: Fit, tests, noisy_id, x: np.ndarray, y: np.ndarray) -> dict[str, Any]:
        """Plot data for the research interface."""
        problem = self.problem
        rng = np.random.default_rng(self.config.seed)

        def sample(x_points: np.ndarray, observed: np.ndarray, count: int = 220) -> dict[str, list[float]]:
            rows = rng.choice(observed.size, min(count, observed.size), replace=False)
            mean, variance = fit.predictive(x_points[rows])
            return {
                "observed": observed[rows].tolist(),
                "predicted": np.nan_to_num(fit.predict(x_points[rows])).tolist(),
                "std": np.sqrt(variance).tolist(),
                "ensemble_mean": mean.tolist(),
            }

        coefficients = []
        leader = fit.leader.model
        if isinstance(leader, SparseModel):
            theta_rows = []
            boot = np.random.default_rng([self.config.seed, 77])
            from .expressions import design_matrix, solve_linear

            theta = design_matrix(leader.terms, x)
            for _ in range(100):
                index = boot.integers(0, y.size, y.size)
                theta_rows.append(solve_linear(theta[index], y[index]))
            stack = np.array(theta_rows)
            for i, term in enumerate(leader.terms):
                scale = term.rebase()  # quoted as the true rule writes it, so the two can be compared
                coefficients.append(
                    {
                        "term": term.signature(problem.names),
                        "value": float(leader.coef[i]) * scale,
                        "low": float(np.percentile(stack[:, i], 2.5)) * scale,
                        "high": float(np.percentile(stack[:, i], 97.5)) * scale,
                        "thetas": [float(f.theta) for f in term.factors if f.nonlinear],
                    }
                )
        return {
            "predictions": {
                "training": sample(x, y),
                "id": sample(noisy_id[0], noisy_id[1]),
                "ood": sample(*tests["ood"]),
            },
            "coefficients": coefficients,
            "inclusion": fit.extra.get("inclusion"),
        }

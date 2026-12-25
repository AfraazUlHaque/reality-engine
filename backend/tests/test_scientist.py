"""The discovery methods, the run loop and the statistics computed from its results."""

import copy

import numpy as np
import pytest
import sympy as sp

from app.evaluation import metrics
from app.evaluation.aggregate import samples_to_recovery, summarise
from app.scientist.config import RunConfig
from app.scientist.experiment_design import test_sets as held_out_sets  # not a test: a hold-out set
from app.scientist.expressions import Factor, SparseModel, Term
from app.scientist.learners import Candidate, _rank, make_learner
from app.scientist.pipeline import DiscoveryRun
from app.scientist.problems import make_problem
from app.scientist.symbolic_discovery.motifs import motif_candidates, refine
from app.scientist.symbolic_discovery.sindy import fit_sindy


@pytest.mark.parametrize("factor", [Factor("sat", 0, 0.4), Factor("exp", 0, 1.3, 0.5)])
def test_factor_derivative_matches_finite_differences(factor, rng):
    x = rng.uniform(0.05, 1.5, (50, 1))
    step = 1e-6
    shifted = [Factor(factor.kind, 0, factor.theta + sign * step, factor.ref).evaluate(x) for sign in (1, -1)]
    np.testing.assert_allclose(factor.derivative(x), (shifted[0] - shifted[1]) / (2 * step), rtol=1e-5, atol=1e-8)


def test_refine_recovers_a_hidden_saturation_constant(rng):
    x = rng.uniform(0.0, 2.0, (200, 1))
    y = 2.0 * x[:, 0] / (x[:, 0] + 0.3)
    fitted = refine(SparseModel([Term((Factor("sat", 0, 1.2),))], np.ones(1)), x, y)
    assert fitted.terms[0].factors[0].theta == pytest.approx(0.3, rel=1e-3)
    assert fitted.coef[0] == pytest.approx(2.0, rel=1e-3)


def test_motif_search_finds_an_exponential_times_a_variable(rng):
    x = np.column_stack([rng.uniform(5, 40, 300), rng.uniform(0.7, 1.3, 300)])
    y = -0.02 * x[:, 0] * np.exp(1.2 * (x[:, 1] - 1.0))
    best = motif_candidates(x, y, 2, [True, True], ["M", "T"])[0]
    assert best.signatures(["M", "T"]) == ["M*exp(T)"]


def test_sparse_fit_never_prefers_a_library_larger_than_half_the_data(rng):
    x = rng.uniform(0, 1, (24, 6))  # degree 2 in six variables is 28 terms: enough to fit any 24 points
    model = fit_sindy(x, x[:, 0] + 0.1 * rng.standard_normal(24), 2)
    assert len(model.terms) <= 12


def test_ranking_drops_hypotheses_with_too_many_parameters():
    small = SparseModel([Term()], np.ones(1))
    large = SparseModel([Term()] * 20, np.ones(20))
    ranked = _rank([Candidate(large, "large", 0.0, -5000.0, 20), Candidate(small, "small", 0.5, -10.0, 1)], 24)
    assert [c.source for c in ranked] == ["small"]


@pytest.mark.parametrize("method", ["sindy", "symbolic", "neural", "hybrid"])
def test_learners_never_read_the_hidden_law(method, rng):
    problem = make_problem("resource_field")
    blind = copy.copy(problem)  # same variables, with everything that describes the truth removed
    blind.truth_expr = blind.truth_latex = blind.truth_terms = blind.laws = blind.truth = None
    x, y = problem.experiment(problem.sample_condition(rng), rng)
    x, y = x[:48], y[:48]
    informed = make_learner(method, problem, 0).fit(x, y).predict(x)
    np.testing.assert_allclose(make_learner(method, blind, 0).fit(x, y).predict(x), informed)


def test_sindy_recovers_gray_scott_exactly_without_noise():
    result = DiscoveryRun(RunConfig(problem="gray_scott", method="sindy", noise=0.0, rounds=3)).execute()
    assert result["final"]["ood_nrmse"] < 1e-3
    assert result["final"]["term_f1"] == 1.0
    assert result["final"]["recovered"]


def test_runs_are_reproducible_and_strategies_share_the_opening():
    def run(strategy: str) -> dict:
        config = RunConfig(problem="locomotion", method="sindy", strategy=strategy, rounds=4, samples=16, seed=3)
        return DiscoveryRun(config).execute(detailed=False)

    first, again, random = run("active"), run("active"), run("random")
    assert first["final"]["ood_rmse"] == again["final"]["ood_rmse"]
    assert [c["expression"] for c in first["candidates"]] == [c["expression"] for c in again["candidates"]]
    chosen = [[r["experiment"]["id"] for r in result["rounds"]] for result in (first, random)]
    assert chosen[0][:2] == chosen[1][:2]  # the same two opening experiments
    assert first["rounds"][2]["experiment"]["gain"] is not None  # then active selection takes over
    assert len(set(chosen[0])) == 4  # no experiment is repeated


@pytest.mark.parametrize(
    "changes",
    [
        {"problem": "gravity"},
        {"method": "oracle"},
        {"strategy": "guess"},
        {"rounds": 1},
        {"samples": 2},
        {"noise": -0.1},
        {"laws": (("drag", 0.2),)},  # the default value is not an override
    ],
)
def test_invalid_run_requests_are_rejected(changes):
    with pytest.raises(ValueError):
        RunConfig(**changes).validate()


@pytest.mark.parametrize("problem", ["metabolism", "resource_field", "locomotion", "gray_scott"])
def test_hold_out_sets_have_something_to_predict(problem):
    sets = held_out_sets(problem, 0)
    for _, target in sets.values():
        assert np.std(target) > 1e-3


def test_coverage_of_a_correct_gaussian_is_near_nominal(rng):
    observed = rng.standard_normal(20000)
    cover = metrics.coverage(np.zeros(20000), np.full(20000, 0.5), 0.5, observed)
    assert cover["90"] == pytest.approx(0.9, abs=0.01)
    assert metrics.calibration_error(cover) < 0.01


def test_symbolic_terms_are_named_by_structure():
    F, M, T, s = sp.symbols("F M T s")
    expression = 0.8 * F - 0.02 * M * sp.exp(1.2 * T) - 0.6 * s**2
    assert metrics.sympy_signatures(expression, ["F", "M", "T", "s"]) == {"F", "M*exp(T)", "s^2"}


def _record(seed: int, strategy: str, errors: list[float], recovered_from: int) -> dict:
    curve = [
        {"round": i + 1, "n_data": 24 * (i + 1), "recovered": i >= recovered_from}
        | {k: error for k in ("id_rmse", "ood_rmse", "ood_nrmse", "term_f1")}
        for i, error in enumerate(errors)
    ]
    return {
        "problem": "metabolism",
        "method": "hybrid",
        "strategy": strategy,
        "seed": seed,
        "rounds": len(errors),
        "samples": 24,
        "noise": 0.05,
        "ablation": "none",
        "final": {"ood_rmse": errors[-1], "recovered": recovered_from < len(errors)},
        "curve": curve,
        "expression": "x",
    }


def test_paired_comparison_needs_six_pairs_for_a_p_value():
    records = []
    for seed in range(6):
        records.append(_record(seed, "random", [1.0, 0.5 + seed / 100], 2))
        records.append(_record(seed, "active", [1.0, 0.1 + seed / 1000], 1))
    comparison = summarise(records)["comparisons"][0]
    assert comparison["pairs"] == 6 and comparison["active_wins_final"] == 6
    assert comparison["p_final"] < 0.05
    assert summarise(records[:6])["comparisons"][0]["p_final"] is None


def test_samples_to_recovery_requires_the_law_to_stay_recovered():
    flickering = _record(0, "active", [1.0, 0.01, 1.0, 0.01, 0.01], 0)
    for point, ok in zip(flickering["curve"], (False, True, False, True, True), strict=True):
        point["recovered"] = ok
    assert samples_to_recovery(flickering) == 96

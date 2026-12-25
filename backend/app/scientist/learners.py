"""The four discovery methods behind one interface.

``learner.fit(x, y)`` returns ranked hypotheses and a predictive ensemble.  The
ensemble drives uncertainty estimates and active experiment selection.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import sympy as sp

from .catalog import METHODS
from .expressions import SparseModel, design_matrix, information_criterion, solve_linear
from .neural_dynamics.ensemble import NeuralEnsemble
from .problems import Problem
from .symbolic_discovery.genetic import GeneticModel, GeneticRegressor, evaluate
from .symbolic_discovery.motifs import motif_candidates, refine, simplify
from .symbolic_discovery.sindy import THRESHOLDS, fit_sindy, sindy_ensemble

Model = SparseModel | GeneticModel | NeuralEnsemble


@dataclass
class Candidate:
    model: Model
    source: str
    rmse: float
    bic: float
    complexity: int
    weight: float = 0.0


@dataclass
class Fit:
    candidates: list[Candidate]  # best first
    members: list[Callable[[np.ndarray], np.ndarray]]
    weights: np.ndarray
    noise_var: float
    extra: dict = field(default_factory=dict)

    @property
    def leader(self) -> Candidate:
        return self.candidates[0]

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.leader.model.predict(x)

    def predictive(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Weighted ensemble mean and epistemic variance."""
        stack = np.stack([m(x) for m in self.members])
        stack = np.nan_to_num(stack, nan=0.0, posinf=1e6, neginf=-1e6)
        mean = self.weights @ stack
        variance = self.weights @ (stack - mean) ** 2
        return mean, variance


def _score(model: Model, x: np.ndarray, y: np.ndarray, k: int) -> Candidate:
    residual = y - np.nan_to_num(model.predict(x), nan=0.0, posinf=1e6, neginf=-1e6)
    rss = float(residual @ residual)
    source = getattr(model, "source", "neural ensemble")
    return Candidate(
        model=model,
        source=source,
        rmse=float(np.sqrt(rss / y.size)),
        bic=information_criterion(rss, y.size, k),
        complexity=model.complexity,
    )


# BIC gaps below this are weak evidence (Kass & Raftery, 1995), so the simpler model wins.
PARSIMONY_WINDOW = 6.0


def _rank(candidates: list[Candidate], n_data: int) -> list[Candidate]:
    """Order by BIC, attach weights exp(-dBIC / 2), then apply the parsimony rule to the leader.

    Hypotheses with more than one parameter for every two observations are dropped: they can
    pass through the data almost exactly, which drives BIC down without meaning anything.
    """
    fitted = [c for c in candidates if 2 * c.model.n_parameters <= n_data]
    candidates[:] = fitted or [min(candidates, key=lambda c: c.model.n_parameters)]
    candidates.sort(key=lambda c: c.bic)
    best = candidates[0].bic
    raw = np.array([np.exp(-0.5 * min(c.bic - best, 60.0)) for c in candidates])
    for c, w in zip(candidates, raw / raw.sum(), strict=True):
        c.weight = float(w)
    close = [c for c in candidates if c.bic - best <= PARSIMONY_WINDOW]
    leader = min(close, key=lambda c: (c.complexity, c.bic))
    candidates.remove(leader)
    candidates.insert(0, leader)
    return candidates


def _bootstrap_sparse(
    model: SparseModel, x: np.ndarray, y: np.ndarray, rng: np.random.Generator, members: int
) -> list[Callable[[np.ndarray], np.ndarray]]:
    theta = design_matrix(model.terms, x)
    out = []
    for _ in range(members):
        index = rng.integers(0, y.size, y.size)
        refit = SparseModel(model.terms, solve_linear(theta[index], y[index]), model.source)
        out.append(refit.predict)
    return out


def _bootstrap_genetic(
    model: GeneticModel, x: np.ndarray, y: np.ndarray, rng: np.random.Generator, members: int
) -> list[Callable[[np.ndarray], np.ndarray]]:
    theta = np.column_stack([np.ones(y.size), *[evaluate(g, x) for g in model.genes]])
    out = []
    for _ in range(members):
        index = rng.integers(0, y.size, y.size)
        coef = solve_linear(theta[index], y[index])
        out.append(GeneticModel(model.genes, float(coef[0]), coef[1:]).predict)
    return out


def _structural_ensemble(
    candidates: list[Candidate], x: np.ndarray, y: np.ndarray, rng: np.random.Generator, top: int = 4, per: int = 8
) -> tuple[list[Callable[[np.ndarray], np.ndarray]], np.ndarray]:
    """Uncertainty over both structure (several hypotheses) and coefficients (bootstrap)."""
    chosen = candidates[:top]
    base = np.array([max(c.weight, 0.02) for c in chosen])
    members: list[Callable[[np.ndarray], np.ndarray]] = []
    weights: list[float] = []
    for c, w in zip(chosen, base / base.sum(), strict=True):
        if isinstance(c.model, SparseModel):
            refits = _bootstrap_sparse(c.model, x, y, rng, per)
        elif isinstance(c.model, GeneticModel):
            refits = _bootstrap_genetic(c.model, x, y, rng, per)
        else:
            refits = [c.model.predict]
        members += refits
        weights += [w / len(refits)] * len(refits)
    return members, np.array(weights)


class Learner:
    def __init__(self, problem: Problem, seed: int) -> None:
        self.problem = problem
        self.seed = seed
        self.rng = np.random.default_rng([seed, 4242])

    def fit(self, x: np.ndarray, y: np.ndarray) -> Fit:
        raise NotImplementedError


class SindyLearner(Learner):
    def fit(self, x: np.ndarray, y: np.ndarray) -> Fit:
        degree = self.problem.degree
        point, ensemble = sindy_ensemble(x, y, degree, self.rng)
        candidates = [_score(point, x, y, point.n_parameters)]
        seen = {frozenset(point.signatures(self.problem.names))}
        for threshold in THRESHOLDS:
            model = fit_sindy(x, y, degree, threshold=threshold)
            key = frozenset(model.signatures(self.problem.names))
            if key not in seen and model.terms:
                seen.add(key)
                candidates.append(_score(model, x, y, model.n_parameters))
        _rank(candidates, y.size)
        weights = np.full(len(ensemble), 1.0 / len(ensemble))
        inclusion: dict[str, float] = {}
        for member in ensemble:
            for signature in member.signatures(self.problem.names):
                inclusion[signature] = inclusion.get(signature, 0.0) + 1.0 / len(ensemble)
        return Fit(
            candidates,
            [m.predict for m in ensemble],
            weights,
            noise_var=candidates[0].rmse ** 2,
            extra={"inclusion": inclusion},
        )


class SymbolicLearner(Learner):
    population = 120
    generations = 30

    def fit(self, x: np.ndarray, y: np.ndarray) -> Fit:
        front = GeneticRegressor(self.rng, self.population, self.generations).fit(x, y)
        candidates = _rank([_score(m, x, y, m.n_parameters) for m in front[:8]], y.size)
        members, weights = _structural_ensemble(candidates, x, y, self.rng)
        return Fit(candidates, members, weights, noise_var=candidates[0].rmse ** 2)


class NeuralLearner(Learner):
    def fit(self, x: np.ndarray, y: np.ndarray) -> Fit:
        network = NeuralEnsemble(self.seed).fit(x, y)
        candidate = _score(network, x, y, network.complexity)
        candidate.weight = 1.0
        outputs = [(lambda inputs, i=i: network.members_predict(inputs)[i]) for i in range(network.members)]
        weights = np.full(network.members, 1.0 / network.members)
        return Fit([candidate], outputs, weights, noise_var=network.noise_var)


class HybridLearner(Learner):
    """Neural-symbolic discovery.

    Candidates come from three generators: motif search on the raw data, motif
    search and genetic programming on the neural ensemble's denoised predictions,
    and SINDy.  Every candidate is then refitted to and scored on the raw data.
    """

    def __init__(
        self, problem: Problem, seed: int, *, neural: bool = True, motifs: bool = True, genetic: bool = True
    ) -> None:
        super().__init__(problem, seed)
        self.use_neural, self.use_motifs, self.use_genetic = neural, motifs, genetic

    def fit(self, x: np.ndarray, y: np.ndarray) -> Fit:
        problem = self.problem
        nonneg = [v.nonneg for v in problem.variables]
        distilled = None
        network = None
        if self.use_neural:
            network = NeuralEnsemble(self.seed, epochs=700).fit(x, y)
            distilled = network.predict(x)

        models: list[Model] = [fit_sindy(x, y, problem.degree)]
        if self.use_motifs:
            found = motif_candidates(x, y, problem.degree, nonneg, problem.names)
            models += found
            if distilled is not None:  # structures proposed from denoised targets, fitted to raw data
                for m in motif_candidates(x, distilled, problem.degree, nonneg, problem.names, keep=3):
                    m.source = "motif search on neural distillation"
                    models.append(refine(m, x, y))
        if self.use_genetic:
            target = y if distilled is None else distilled
            label = "genetic programming" + ("" if distilled is None else " on neural distillation")
            front = GeneticRegressor(self.rng, population=100, generations=20).fit(x, target)
            for m in front[:4]:
                theta = np.column_stack([np.ones(y.size), *[evaluate(g, x) for g in m.genes]])
                coef = solve_linear(theta, y)
                models.append(GeneticModel(m.genes, float(coef[0]), coef[1:], source=label))

        candidates: list[Candidate] = []
        seen: set = set()
        for model in models:
            if isinstance(model, SparseModel):
                model = simplify(model, x, y)
                key = frozenset(model.signatures(problem.names))
            else:
                key = tuple(model.genes)
            if key in seen:
                continue
            seen.add(key)
            candidates.append(_score(model, x, y, model.n_parameters))
        _rank(candidates, y.size)
        candidates = candidates[:10]
        members, weights = _structural_ensemble(candidates, x, y, self.rng)
        extra = {}
        if network is not None:
            extra["neural_rmse"] = float(np.sqrt(np.mean((y - distilled) ** 2)))
        return Fit(candidates, members, weights, noise_var=candidates[0].rmse ** 2, extra=extra)


def make_learner(method: str, problem: Problem, seed: int, **options: bool) -> Learner:
    if method == "sindy":
        return SindyLearner(problem, seed)
    if method == "symbolic":
        return SymbolicLearner(problem, seed)
    if method == "neural":
        return NeuralLearner(problem, seed)
    if method == "hybrid":
        return HybridLearner(problem, seed, **options)
    raise ValueError(f"unknown method '{method}' (choose from {', '.join(METHODS)})")


def symbols_for(problem: Problem) -> list[sp.Symbol]:
    return [sp.Symbol(v.name) for v in problem.variables]


def latex_names(problem: Problem) -> dict[sp.Symbol, str]:
    return {sp.Symbol(v.name): v.latex for v in problem.variables}

"""Sparse regression over a library that includes parameterised motifs.

1. Build monomials plus saturating and exponential motifs on a coarse grid of
   their nonlinear constant.
2. Beam search over supports, scoring every candidate column at once through
   orthogonal projections.
3. Refine the nonlinear constants by variable projection (Golub & Pereyra, 1973):
   the linear coefficients are solved exactly inside a nonlinear least squares.
"""

from __future__ import annotations

import numpy as np
from scipy.optimize import least_squares

from ..expressions import (
    Factor,
    SparseModel,
    Term,
    design_matrix,
    information_criterion,
    polynomial_terms,
    solve_linear,
)

SATURATION_GRID = (0.1, 0.3, 0.8)
EXPONENT_GRID = (-1.0, -0.45, -0.2, -0.09, 0.09, 0.2, 0.45, 1.0)  # units of 1 / std(x)
# Largest exponent the refinement may reach, same units.  At 2 a factor already varies some
# 3000-fold across two standard deviations either side; steeper fits are noise that explodes
# as soon as it is extrapolated.
EXPONENT_LIMIT = 2.0


def motif_library(x: np.ndarray, degree: int, nonneg: list[bool]) -> list[Term]:
    n_vars = x.shape[1]
    terms = polynomial_terms(n_vars, degree)
    multipliers: list[tuple[Factor, ...]] = [()] + [(Factor("var", j),) for j in range(n_vars)]
    for j in range(n_vars):
        spread = float(np.std(x[:, j]))
        if spread < 1e-9:
            continue
        motifs: list[Factor] = []
        if nonneg[j]:
            scale = float(np.mean(np.abs(x[:, j]))) or spread
            motifs += [Factor("sat", j, g * scale) for g in SATURATION_GRID]
        motifs += [Factor("exp", j, g / spread, float(np.mean(x[:, j]))) for g in EXPONENT_GRID]
        for motif in motifs:
            for mult in multipliers:
                terms.append(Term((*mult, motif)))
    return terms


class _Scorer:
    """Residual sums of squares and column gains computed from the Gram matrix.

    Working with G = X'X (unit-norm columns) makes each evaluation independent of
    the number of samples, so the search can afford a wide beam.
    """

    def __init__(self, theta: np.ndarray, y: np.ndarray) -> None:
        norms = np.linalg.norm(theta, axis=0)
        self.usable = norms > 1e-12
        columns = theta / np.where(self.usable, norms, 1.0)
        self.gram = columns.T @ columns
        self.moment = columns.T @ y
        self.total = float(y @ y)

    def gains(self, support: tuple[int, ...]) -> tuple[float, np.ndarray]:
        """RSS of ``support`` and the reduction each further column would achieve."""
        if support:
            index = list(support)
            g_ss = self.gram[np.ix_(index, index)] + 1e-10 * np.eye(len(index))
            solved = np.linalg.solve(g_ss, np.column_stack([self.moment[index], self.gram[index]]))
            beta, projection = solved[:, 0], solved[:, 1:]
            rss = max(self.total - float(self.moment[index] @ beta), 0.0)
            correlation = self.moment - self.gram[:, index] @ beta
            power = np.diag(self.gram) - np.einsum("ij,ji->i", self.gram[:, index], projection)
        else:
            rss, correlation, power = self.total, self.moment, np.diag(self.gram)
        valid = (power > 1e-7) & self.usable
        gain = np.where(valid, correlation**2 / np.maximum(power, 1e-30), -1.0)
        return rss, np.minimum(gain, rss)


def _best_additions(gain: np.ndarray, signatures: list[str], taken: set[str], count: int) -> list[int]:
    """Highest-gain columns with distinct signatures not already in the support."""
    out: list[int] = []
    chosen: set[str] = set(taken)
    for i in np.argsort(-gain):
        if gain[i] <= 0 or len(out) >= count:
            break
        if signatures[i] not in chosen:
            chosen.add(signatures[i])
            out.append(int(i))
    return out


def _exchange(scorer: _Scorer, support, signatures, sweeps: int = 4) -> tuple[float, tuple[int, ...]]:
    """Swap one term at a time for the best alternative until nothing improves."""
    current = list(support)
    rss = scorer.gains(tuple(current))[0]
    for _ in range(sweeps):
        changed = False
        for position in range(len(current)):
            rest = tuple(current[:position] + current[position + 1 :])
            base, gain = scorer.gains(rest)
            best = _best_additions(gain, signatures, {signatures[i] for i in rest}, 1)
            if best and base - gain[best[0]] < rss * (1 - 1e-6):
                current[position] = best[0]
                rss = max(base - float(gain[best[0]]), 0.0)
                changed = True
        if not changed:
            break
    return rss, tuple(current)


def beam_search(
    theta: np.ndarray, y: np.ndarray, signatures: list[str], max_terms: int = 7, beam: int = 40
) -> list[tuple[float, tuple[int, ...]]]:
    """Good supports of every size up to ``max_terms``: (BIC, column indices), best first."""
    n = y.size
    scorer = _Scorer(theta, y)
    frontier: list[tuple[float, tuple[int, ...]]] = [(scorer.total, ())]
    found: dict[frozenset[str], tuple[float, tuple[int, ...]]] = {}
    for size in range(1, max_terms + 1):
        level: dict[frozenset[str], tuple[float, tuple[int, ...]]] = {}
        for _, support in frontier:
            rss0, gain = scorer.gains(support)
            for i in _best_additions(gain, signatures, {signatures[j] for j in support}, beam):
                grown = (*support, i)
                key = frozenset(signatures[j] for j in grown)  # one entry per structure
                rss = max(rss0 - float(gain[i]), 0.0)
                if key not in level or rss < level[key][0]:
                    level[key] = (rss, grown)
        if not level:
            break
        frontier = sorted(level.values(), key=lambda e: e[0])[:beam]
        for rank, (rss, support) in enumerate(frontier):
            options = [(rss, support)]
            if rank < 16:
                options.append(_exchange(scorer, support, signatures))
            for r, chosen in options:
                key = frozenset(signatures[j] for j in chosen)
                score = information_criterion(r, n, size)
                if key not in found or score < found[key][0]:
                    found[key] = (score, chosen)
    return sorted(found.values(), key=lambda e: e[0])


def refine(model: SparseModel, x: np.ndarray, y: np.ndarray, max_evaluations: int = 40) -> SparseModel:
    """Fit the nonlinear constants (variable projection) and then the coefficients."""
    slots = [(i, j) for i, t in enumerate(model.terms) for j, f in enumerate(t.factors) if f.nonlinear]
    if not slots:
        return SparseModel(model.terms, solve_linear(design_matrix(model.terms, x), y), model.source)

    def rebuild(params: np.ndarray) -> list[Term]:
        factors = [list(t.factors) for t in model.terms]
        for value, (i, j) in zip(params, slots, strict=True):
            old = factors[i][j]
            factors[i][j] = Factor(old.kind, old.var, float(value), old.ref)
        return [Term(tuple(f)) for f in factors]

    start, lower, upper = [], [], []
    for i, j in slots:
        factor = model.terms[i].factors[j]
        spread = max(float(np.std(x[:, factor.var])), 1e-6)
        if factor.kind == "sat":
            start.append(factor.theta)
            lower.append(1e-3 * spread)
            upper.append(50.0 * spread)
        else:
            start.append(factor.theta)
            lower.append(-EXPONENT_LIMIT / spread)
            upper.append(EXPONENT_LIMIT / spread)
    start_array = np.clip(start, lower, upper)
    scale = max(float(np.std(y)), 1e-12)

    def residuals(params: np.ndarray) -> np.ndarray:
        theta = design_matrix(rebuild(params), x)
        return (y - theta @ solve_linear(theta, y)) / scale

    def jacobian(params: np.ndarray) -> np.ndarray:
        """Kaufman's approximation: each column of theta moves only the unexplained part."""
        terms = rebuild(params)
        theta = design_matrix(terms, x)
        coef = solve_linear(theta, y)
        moved = np.column_stack([coef[i] * terms[i].derivative(x, j) for i, j in slots])
        basis = np.linalg.qr(theta / np.maximum(np.linalg.norm(theta, axis=0), 1e-30))[0]
        return -(moved - basis @ (basis.T @ moved)) / scale

    solution = least_squares(residuals, start_array, jac=jacobian, bounds=(lower, upper), max_nfev=max_evaluations)
    terms = rebuild(solution.x)
    return SparseModel(terms, solve_linear(design_matrix(terms, x), y), model.source)


def model_bic(model: SparseModel, x: np.ndarray, y: np.ndarray) -> float:
    residual = y - model.predict(x)
    return information_criterion(float(residual @ residual), y.size, model.n_parameters)


def _simplifications(model: SparseModel):
    """Structurally smaller variants: drop a term, drop a motif, or linearise a motif."""
    for i, term in enumerate(model.terms):
        rest = model.terms[:i] + model.terms[i + 1 :]
        if rest:
            yield rest
        for j, factor in enumerate(term.factors):
            if not factor.nonlinear:
                continue
            others = term.factors[:j] + term.factors[j + 1 :]
            for replacement in (others, (*others, Factor("var", factor.var))):
                yield [*model.terms[:i], Term(replacement), *model.terms[i + 1 :]]


def simplify(model: SparseModel, x: np.ndarray, y: np.ndarray) -> SparseModel:
    """Greedy descent in BIC over smaller structures (each nonlinear constant costs a parameter)."""
    current, score = model, model_bic(model, x, y)
    improved = True
    while improved:
        improved = False
        best: tuple[float, SparseModel] | None = None
        for terms in _simplifications(current):
            if len({tuple(sorted((f.kind, f.var) for f in t.factors)) for t in terms}) < len(terms):
                continue  # would duplicate a term
            trial = refine(SparseModel(terms, np.zeros(len(terms)), current.source), x, y, max_evaluations=8)
            value = model_bic(trial, x, y)
            if value < score and (best is None or value < best[0]):
                best = (value, trial)
        if best is not None:
            (score, current), improved = best, True
    return current


def motif_candidates(
    x: np.ndarray, y: np.ndarray, degree: int, nonneg: list[bool], names: list[str], keep: int = 5
) -> list[SparseModel]:
    """Best supports from the motif library.

    The grid only approximates each nonlinear constant, so the leading supports of
    every size are refined first and only then compared by BIC.
    """
    library = motif_library(x, degree, nonneg)
    theta = design_matrix(library, x)
    signatures = [t.signature(names) for t in library]
    per_size: dict[int, int] = {}
    shortlist: list[SparseModel] = []
    for _, support in beam_search(theta, y, signatures):
        size = len(support)
        if per_size.get(size, 0) >= 4:
            continue
        per_size[size] = per_size.get(size, 0) + 1
        terms = [library[i] for i in support]
        shortlist.append(SparseModel(terms, solve_linear(theta[:, support], y), source="motif search"))

    refined = [refine(m, x, y, max_evaluations=15) for m in shortlist]
    refined.sort(key=lambda m: model_bic(m, x, y))
    out: list[SparseModel] = []
    structures: set[frozenset[str]] = set()
    for model in refined[: keep + 2]:
        model = simplify(model, x, y)
        structure = frozenset(model.signatures(names))
        if structure not in structures:
            structures.add(structure)
            out.append(model)
    out.sort(key=lambda m: model_bic(m, x, y))
    return out[:keep]

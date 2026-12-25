"""Multi-gene genetic-programming symbolic regression, written for this project.

An individual is a handful of small expression trees ("genes"); the model is the
best linear combination of them, solved in closed form, so evolution only has to
find the right nonlinear shapes (the multigene idea of GPTIPS, Searson, 2015).
Fitness is a BIC with a parsimony charge per tree node.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import sympy as sp
from scipy.optimize import least_squares

from ..expressions import information_criterion

# A tree is a nested tuple: ("x", j) ("c", value) ("add", a, b) ("mul", a, b) ("sub", a, b)
# ("div", a, b) ("sq", a) ("exp", rate, a)
Tree = tuple
BINARY = ("add", "sub", "mul", "div")
MAX_DEPTH = 3
MAX_GENES = 6
PARSIMONY = 0.12


def size(tree: Tree) -> int:
    kind = tree[0]
    if kind in ("x", "c"):
        return 1
    if kind == "sq":
        return 1 + size(tree[1])
    if kind == "exp":
        return 1 + size(tree[2])
    return 1 + size(tree[1]) + size(tree[2])


def evaluate(tree: Tree, x: np.ndarray) -> np.ndarray:
    kind = tree[0]
    if kind == "x":
        return x[:, tree[1]]
    if kind == "c":
        return np.full(x.shape[0], tree[1])
    if kind == "sq":
        a = evaluate(tree[1], x)
        return a * a
    if kind == "exp":
        return np.exp(np.clip(tree[1] * evaluate(tree[2], x), -30.0, 30.0))
    a, b = evaluate(tree[1], x), evaluate(tree[2], x)
    if kind == "add":
        return a + b
    if kind == "sub":
        return a - b
    if kind == "mul":
        return a * b
    return a / np.where(np.abs(b) < 1e-6, np.nan, b)


def to_sympy(tree: Tree, symbols: list[sp.Symbol]) -> sp.Expr:
    kind = tree[0]
    if kind == "x":
        return symbols[tree[1]]
    if kind == "c":
        return sp.Float(float(f"{tree[1]:.3g}"), 3)
    if kind == "sq":
        return to_sympy(tree[1], symbols) ** 2
    if kind == "exp":
        return sp.exp(sp.Float(float(f"{tree[1]:.3g}"), 3) * to_sympy(tree[2], symbols))
    a, b = to_sympy(tree[1], symbols), to_sympy(tree[2], symbols)
    return {"add": a + b, "sub": a - b, "mul": a * b, "div": a / b}[kind]


@dataclass
class GeneticModel:
    genes: list[Tree]
    intercept: float
    coef: np.ndarray
    score: float = np.inf
    rmse: float = np.inf
    source: str = "genetic programming"

    def predict(self, x: np.ndarray) -> np.ndarray:
        out = np.full(x.shape[0], self.intercept)
        for c, gene in zip(self.coef, self.genes, strict=True):
            out += c * evaluate(gene, x)
        return np.nan_to_num(out, nan=0.0, posinf=1e6, neginf=-1e6)

    @property
    def complexity(self) -> int:
        return sum(size(g) for g in self.genes) + 1

    @property
    def n_parameters(self) -> int:
        return len(self.genes) + 1 + sum(_count_constants(g) for g in self.genes)

    def expression(self, symbols: list[sp.Symbol], digits: int = 3) -> sp.Expr:
        total: sp.Expr = sp.Float(float(f"{self.intercept:.{digits}g}"), digits)
        for c, gene in zip(self.coef, self.genes, strict=True):
            total += sp.Float(float(f"{c:.{digits}g}"), digits) * to_sympy(gene, symbols)
        return total


def _count_constants(tree: Tree) -> int:
    kind = tree[0]
    if kind == "x":
        return 0
    if kind == "c":
        return 1
    if kind == "sq":
        return _count_constants(tree[1])
    if kind == "exp":
        return 1 + _count_constants(tree[2])
    return _count_constants(tree[1]) + _count_constants(tree[2])


def constant_paths(tree: Tree, path: tuple[int, ...] = ()) -> list[tuple[int, ...]]:
    """Positions of the numeric constants (leaves and exponential rates) in a tree."""
    kind = tree[0]
    if kind == "x":
        return []
    if kind == "c":
        return [(*path, 1)]
    found = [(*path, 1)] if kind == "exp" else []
    start = 2 if kind == "exp" else 1
    for i in range(start, len(tree)):
        found += constant_paths(tree[i], (*path, i))
    return found


def get_at(tree: Tree, path: tuple[int, ...]):
    for i in path:
        tree = tree[i]
    return tree


def set_at(tree: Tree, path: tuple[int, ...], value: float) -> Tree:
    if not path:
        return value  # type: ignore[return-value]
    parts = list(tree)
    parts[path[0]] = set_at(tree[path[0]], path[1:], value)
    return tuple(parts)


def optimise_constants(model: GeneticModel, x: np.ndarray, y: np.ndarray, max_evaluations: int = 20) -> list[Tree]:
    """Tune the constants inside the genes, solving the linear weights exactly (variable projection)."""
    slots = [(i, path) for i, gene in enumerate(model.genes) for path in constant_paths(gene)]
    if not slots:
        return model.genes
    start = np.array([get_at(model.genes[i], path) for i, path in slots], dtype=float)
    scale = max(float(np.std(y)), 1e-12)

    def rebuild(values: np.ndarray) -> list[Tree]:
        genes = list(model.genes)
        for value, (i, path) in zip(values, slots, strict=True):
            genes[i] = set_at(genes[i], path, float(value))
        return genes

    def residuals(values: np.ndarray) -> np.ndarray:
        with np.errstate(all="ignore"):
            theta = np.column_stack([np.ones(y.size), *[evaluate(g, x) for g in rebuild(values)]])
        if not np.isfinite(theta).all():
            return np.full(y.size, 1e3)
        coef, *_ = np.linalg.lstsq(theta, y, rcond=1e-10)
        return (y - theta @ coef) / scale

    solution = least_squares(residuals, start, max_nfev=max_evaluations, x_scale=np.abs(start) + 0.1)
    return rebuild(solution.x)


def _count_constants_in(model: GeneticModel) -> int:
    return sum(_count_constants(g) for g in model.genes)


class GeneticRegressor:
    def __init__(
        self,
        rng: np.random.Generator,
        population: int = 120,
        generations: int = 30,
    ) -> None:
        self.rng = rng
        self.population = population
        self.generations = generations

    # -- tree construction
    def _leaf(self, x: np.ndarray) -> Tree:
        if self.rng.random() < 0.85:
            return ("x", int(self.rng.integers(x.shape[1])))
        return ("c", float(self.rng.choice([0.1, 0.25, 0.5, 1.0, 2.0]) * self.rng.uniform(0.6, 1.4)))

    def _tree(self, x: np.ndarray, depth: int) -> Tree:
        if depth <= 0 or self.rng.random() < 0.3:
            return self._leaf(x)
        roll = self.rng.random()
        if roll < 0.45:
            return ("mul", self._tree(x, depth - 1), self._tree(x, depth - 1))
        if roll < 0.62:
            return ("div", self._tree(x, depth - 1), ("add", self._tree(x, depth - 1), self._leaf(x)))
        if roll < 0.72:
            return ("sq", self._tree(x, depth - 1))
        if roll < 0.86:
            variable = int(self.rng.integers(x.shape[1]))
            spread = max(float(np.std(x[:, variable])), 1e-3)
            # Rates in natural units or relative to the variable's spread, either sign.
            rate = self.rng.choice([-1.0, 1.0]) * self.rng.uniform(0.3, 2.0)
            if self.rng.random() < 0.4:
                rate *= 0.3 / spread
            return ("exp", float(rate), ("x", variable))
        return (str(self.rng.choice(["add", "sub"])), self._tree(x, depth - 1), self._tree(x, depth - 1))

    def _mutate_tree(self, tree: Tree, x: np.ndarray, depth: int = 0) -> Tree:
        kind = tree[0]
        if self.rng.random() < 0.3 or kind in ("x", "c"):
            if kind == "c":
                return ("c", float(tree[1] * np.exp(self.rng.normal(0.0, 0.4))))
            return self._tree(x, MAX_DEPTH - depth)
        if kind == "sq":
            return ("sq", self._mutate_tree(tree[1], x, depth + 1))
        if kind == "exp":
            if self.rng.random() < 0.5:
                return ("exp", float(tree[1] * np.exp(self.rng.normal(0.0, 0.35))), tree[2])
            return ("exp", tree[1], self._mutate_tree(tree[2], x, depth + 1))
        side = 1 if self.rng.random() < 0.5 else 2
        parts = list(tree)
        parts[side] = self._mutate_tree(tree[side], x, depth + 1)
        return tuple(parts)

    # -- evaluation
    def _fit(self, genes: list[Tree], x: np.ndarray, y: np.ndarray, cache: dict) -> GeneticModel | None:
        columns, kept = [], []
        for gene in genes:
            column = cache.get(gene)
            if column is None:
                with np.errstate(all="ignore"):
                    column = evaluate(gene, x)
                if not np.isfinite(column).all() or np.std(column) < 1e-10:
                    column = False
                cache[gene] = column
            if column is not False and gene not in kept:
                columns.append(column)
                kept.append(gene)
        if not kept:
            return None
        theta = np.column_stack([np.ones(y.size), *columns])
        scale = np.linalg.norm(theta, axis=0)
        theta_n = theta / scale
        gram = theta_n.T @ theta_n
        gram[np.diag_indices_from(gram)] += 1e-9
        coef_n = np.linalg.solve(gram, theta_n.T @ y)
        residual = y - theta_n @ coef_n
        rss = float(residual @ residual)
        coef = coef_n / scale
        model = GeneticModel(kept, float(coef[0]), coef[1:], rmse=float(np.sqrt(rss / y.size)))
        model.score = information_criterion(rss, y.size, model.n_parameters) + PARSIMONY * np.log(y.size) * (
            model.complexity
        )
        return model

    def fit(self, x: np.ndarray, y: np.ndarray) -> list[GeneticModel]:
        """Evolve and return a Pareto front (complexity vs. error), best score first."""
        rng = self.rng
        cache: dict = {}
        population: list[GeneticModel] = []
        while len(population) < self.population:
            genes = [self._tree(x, int(rng.integers(1, MAX_DEPTH))) for _ in range(int(rng.integers(1, MAX_GENES)))]
            if rng.random() < 0.3:  # some individuals start from plain linear terms
                genes += [("x", int(j)) for j in rng.choice(x.shape[1], min(2, x.shape[1]), replace=False)]
            model = self._fit(genes[:MAX_GENES], x, y, cache)
            if model:
                population.append(model)

        best_by_complexity: dict[int, GeneticModel] = {}

        def remember(model: GeneticModel) -> None:
            current = best_by_complexity.get(model.complexity)
            if current is None or model.rmse < current.rmse:
                best_by_complexity[model.complexity] = model

        def tournament() -> GeneticModel:
            picks = rng.integers(0, len(population), 4)
            return min((population[i] for i in picks), key=lambda m: m.score)

        for generation in range(self.generations):
            population.sort(key=lambda m: m.score)
            if generation % 6 == 5:  # polish the constants of the current best
                for i in range(4):
                    tuned = self._fit(optimise_constants(population[i], x, y), x, y, cache)
                    if tuned and tuned.score < population[i].score:
                        population[i] = tuned
                population.sort(key=lambda m: m.score)
            for model in population[:20]:
                remember(model)
            children = population[: max(4, self.population // 12)]
            while len(children) < self.population:
                a, b = tournament(), tournament()
                genes = list(a.genes)
                roll = rng.random()
                if roll < 0.35:  # exchange genes between parents
                    pool = list(dict.fromkeys(a.genes + b.genes))
                    take = int(rng.integers(1, min(len(pool), MAX_GENES) + 1))
                    genes = [pool[i] for i in rng.choice(len(pool), take, replace=False)]
                elif roll < 0.7:
                    i = int(rng.integers(len(genes)))
                    genes[i] = self._mutate_tree(genes[i], x)
                elif roll < 0.85 and len(genes) < MAX_GENES:
                    genes.append(self._tree(x, int(rng.integers(1, MAX_DEPTH + 1))))
                elif len(genes) > 1:
                    contributions = [abs(c) * np.std(cache[g]) for c, g in zip(a.coef, a.genes, strict=True)]
                    del genes[int(np.argmin(contributions))]
                model = self._fit([g for g in genes if size(g) <= 15][:MAX_GENES], x, y, cache)
                if model:
                    children.append(model)
            population = children
            if len(cache) > 6000:
                cache.clear()
                for model in population:
                    self._fit(model.genes, x, y, cache)

        for model in population:
            remember(model)
        for complexity, model in list(best_by_complexity.items()):
            if _count_constants_in(model) and model.score < min(m.score for m in best_by_complexity.values()) + 80:
                tuned = self._fit(optimise_constants(model, x, y, 30), x, y, cache)
                if tuned and tuned.rmse < model.rmse:
                    best_by_complexity[complexity] = tuned
        front: list[GeneticModel] = []
        lowest = np.inf
        for complexity in sorted(best_by_complexity):
            model = best_by_complexity[complexity]
            if model.rmse < lowest * 0.98:
                front.append(model)
                lowest = model.rmse
        return sorted(front, key=lambda m: m.score)

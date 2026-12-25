"""Sparse symbolic models: a weighted sum of terms, each a product of simple factors.

Factors are ``x`` itself, the saturating motif ``x / (x + theta)`` and the
exponential motif ``exp(theta (x - ref))``.  ``theta`` is a fitted nonlinear
constant.  Term *signatures* drop the constants so structures can be compared.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import combinations_with_replacement

import numpy as np
import sympy as sp


@dataclass(frozen=True)
class Factor:
    kind: str  # "var" | "sat" | "exp"
    var: int
    theta: float = 0.0
    ref: float = 0.0

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        column = x[:, self.var]
        if self.kind == "var":
            return column
        if self.kind == "sat":
            return column / np.maximum(column + self.theta, 1e-6)
        return np.exp(np.clip(self.theta * (column - self.ref), -30.0, 30.0))

    def derivative(self, x: np.ndarray) -> np.ndarray:
        """Change of the factor with its nonlinear constant ``theta``."""
        column = x[:, self.var]
        if self.kind == "sat":
            below = np.maximum(column + self.theta, 1e-6)
            return np.where(column + self.theta > 1e-6, -column / below**2, 0.0)
        if self.kind == "exp":
            shifted = column - self.ref
            argument = self.theta * shifted
            return np.where(np.abs(argument) < 30.0, shifted * np.exp(np.clip(argument, -30.0, 30.0)), 0.0)
        return np.zeros_like(column)

    @property
    def nonlinear(self) -> bool:
        return self.kind != "var"


@dataclass(frozen=True)
class Term:
    factors: tuple[Factor, ...] = ()

    def evaluate(self, x: np.ndarray) -> np.ndarray:
        out = np.ones(x.shape[0])
        for f in self.factors:
            out = out * f.evaluate(x)
        return out

    def derivative(self, x: np.ndarray, position: int) -> np.ndarray:
        """Change of the term with the constant of its factor at ``position``."""
        out = np.ones(x.shape[0])
        for j, f in enumerate(self.factors):
            out = out * (f.derivative(x) if j == position else f.evaluate(x))
        return out

    def signature(self, names: Sequence[str]) -> str:
        powers: dict[str, int] = {}
        for f in self.factors:
            token = names[f.var] if f.kind == "var" else f"{f.kind}({names[f.var]})"
            powers[token] = powers.get(token, 0) + 1
        return signature_from_powers(powers)

    @property
    def n_nonlinear(self) -> int:
        return sum(f.nonlinear for f in self.factors)

    def rebase(self, reference: float = 1.0) -> float:
        """Multiplier that restates the coefficient with exponentials measured from ``reference``."""
        shift = sum(f.theta * (reference - f.ref) for f in self.factors if f.kind == "exp")
        return float(np.exp(np.clip(shift, -30.0, 30.0)))

    def to_sympy(self, symbols: Sequence[sp.Symbol], digits: int = 3) -> sp.Expr:
        expr: sp.Expr = sp.Integer(1)
        for f in self.factors:
            x = symbols[f.var]
            if f.kind == "var":
                expr *= x
            elif f.kind == "sat":
                expr *= x / (x + _round(f.theta, digits))
            else:
                expr *= sp.exp(_round(f.theta, digits) * (x - _round(f.ref, digits)))
        return expr


def signature_from_powers(powers: dict[str, int]) -> str:
    if not powers:
        return "1"
    # Exponential and saturating factors are written after their multipliers.
    ordered = sorted(powers, key=lambda t: ("(" in t, t))
    return "*".join(t if powers[t] == 1 else f"{t}^{powers[t]}" for t in ordered)


def _round(value: float, digits: int) -> sp.Float:
    return sp.Float(float(f"{value:.{digits}g}"), digits)


def polynomial_terms(n_vars: int, degree: int) -> list[Term]:
    """All monomials up to ``degree``, constant first."""
    terms = [Term()]
    for d in range(1, degree + 1):
        for combo in combinations_with_replacement(range(n_vars), d):
            terms.append(Term(tuple(Factor("var", j) for j in combo)))
    return terms


def design_matrix(terms: Sequence[Term], x: np.ndarray) -> np.ndarray:
    return np.column_stack([t.evaluate(x) for t in terms]) if terms else np.zeros((x.shape[0], 0))


def solve_linear(theta: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Least squares with column scaling for conditioning."""
    if theta.shape[1] == 0:
        return np.zeros(0)
    scale = np.linalg.norm(theta, axis=0)
    scale[scale == 0] = 1.0
    coef, *_ = np.linalg.lstsq(theta / scale, y, rcond=1e-10)
    return coef / scale


@dataclass
class SparseModel:
    terms: list[Term]
    coef: np.ndarray
    source: str = "sparse"

    def predict(self, x: np.ndarray) -> np.ndarray:
        if not self.terms:
            return np.zeros(x.shape[0])
        return design_matrix(self.terms, x) @ self.coef

    @property
    def complexity(self) -> int:
        return len(self.terms) + sum(t.n_nonlinear for t in self.terms)

    @property
    def n_parameters(self) -> int:
        return self.complexity

    def term_table(self, names: Sequence[str]) -> list[dict[str, float | str]]:
        return [
            {"term": t.signature(names), "coefficient": float(c)} for t, c in zip(self.terms, self.coef, strict=True)
        ]

    def expression(self, symbols: Sequence[sp.Symbol], digits: int = 3) -> sp.Expr:
        total: sp.Expr = sp.Integer(0)
        for term, c in zip(self.terms, self.coef, strict=True):
            total += _round(float(c), digits) * term.to_sympy(symbols, digits)
        return total

    def signatures(self, names: Sequence[str]) -> list[str]:
        return [t.signature(names) for t in self.terms]

    def pruned(self, x: np.ndarray, y_scale: float, tolerance: float = 0.01) -> SparseModel:
        """Drop terms whose contribution is negligible compared with the target's spread."""
        if not self.terms:
            return self
        contribution = np.std(design_matrix(self.terms, x) * self.coef, axis=0)
        constant = np.array([not t.factors for t in self.terms])
        contribution[constant] = np.abs(self.coef[constant])
        keep = contribution > tolerance * y_scale
        return SparseModel([t for t, k in zip(self.terms, keep, strict=True) if k], self.coef[keep], self.source)


def information_criterion(rss: float, n: int, k: int) -> float:
    """Bayesian information criterion for Gaussian residuals (up to a constant)."""
    return float(n * np.log(max(rss / n, 1e-24)) + k * np.log(n))

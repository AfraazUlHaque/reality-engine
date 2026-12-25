"""Metric definitions (see research/metrics.md for the formulas and their limits)."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import sympy as sp
from scipy.stats import norm

from ..scientist.expressions import SparseModel, signature_from_powers

RECOVERY_THRESHOLD = 0.05  # out-of-distribution NRMSE below this counts as "law recovered"
LEVELS = (0.5, 0.8, 0.9, 0.95)
Predict = Callable[[np.ndarray], np.ndarray]


def rmse(prediction: np.ndarray, truth: np.ndarray) -> float:
    error = np.nan_to_num(prediction, nan=1e6, posinf=1e6, neginf=-1e6) - truth
    return float(np.sqrt(np.mean(np.minimum(np.abs(error), 1e6) ** 2)))


def coverage(mean: np.ndarray, variance: np.ndarray, noise_var: float, observed: np.ndarray) -> dict[str, float]:
    """Fraction of observations inside each nominal central predictive interval."""
    sigma = np.sqrt(np.maximum(variance + noise_var, 1e-30))
    z = np.abs(observed - mean) / sigma
    return {f"{int(level * 100)}": float(np.mean(z <= norm.ppf(0.5 + level / 2))) for level in LEVELS}


def calibration_error(cover: dict[str, float]) -> float:
    """Mean absolute gap between nominal and empirical coverage."""
    return float(np.mean([abs(cover[f"{int(level * 100)}"] - level) for level in LEVELS]))


def variable_dependence(predict: Predict, x: np.ndarray, seed: int = 0, threshold: float = 0.05) -> list[bool]:
    """Which inputs matter: permute one column and see whether predictions move."""
    rng = np.random.default_rng(seed)
    base = predict(x)
    scale = max(float(np.std(base)), 1e-12)
    out = []
    for j in range(x.shape[1]):
        shuffled = x.copy()
        shuffled[:, j] = rng.permutation(shuffled[:, j])
        out.append(bool(rmse(predict(shuffled), base) > threshold * scale))
    return out


def f1(found: set, true: set) -> tuple[float, float, float]:
    """Precision, recall and F1 of a discovered set against the true set."""
    if not found and not true:
        return 1.0, 1.0, 1.0
    hits = len(found & true)
    precision = hits / len(found) if found else 0.0
    recall = hits / len(true) if true else 0.0
    score = 2 * precision * recall / (precision + recall) if hits else 0.0
    return precision, recall, score


def canonical_coefficients(model: SparseModel, names: list[str], reference: float = 1.0) -> dict[str, float]:
    """Coefficient per term signature, with exponential motifs re-centred at ``reference``."""
    out: dict[str, float] = {}
    for term, coef in zip(model.terms, model.coef, strict=True):
        signature = term.signature(names)
        out[signature] = out.get(signature, 0.0) + float(coef) * term.rebase(reference)
    return out


def coefficient_error(found: dict[str, float], true: dict[str, float]) -> float | None:
    """Median relative error over the true terms that were found."""
    errors = [abs(found[k] - v) / abs(v) for k, v in true.items() if k in found and v != 0]
    return float(np.median(errors)) if errors else None


def sympy_signatures(expr: sp.Expr, names: list[str]) -> set[str]:
    """Structural signatures of the additive terms of a symbolic expression."""
    symbols = {sp.Symbol(n): n for n in names}
    out: set[str] = set()
    try:
        expanded = sp.expand(expr, deep=False, power_exp=False, power_base=False, log=False)
    except Exception:  # sympy can fail on pathological evolved expressions
        return {"other"}
    for term in sp.Add.make_args(expanded):
        coefficient, rest = term.as_coeff_Mul(rational=False)  # floats count as coefficients
        factors = () if rest == 1 else sp.Mul.make_args(rest)
        if not factors:
            if abs(float(coefficient)) > 1e-12:
                out.add("1")
            continue
        powers: dict[str, int] = {}
        inverses: list[str] = []
        unknown = False
        for factor in factors:
            base, exponent = factor.as_base_exp()
            if isinstance(factor, sp.exp):
                inner = factor.args[0].free_symbols
                poly = sp.expand(factor.args[0])
                if len(inner) == 1 and poly.is_polynomial() and sp.degree(poly, next(iter(inner))) == 1:
                    token = f"exp({symbols[next(iter(inner))]})"
                    powers[token] = powers.get(token, 0) + 1
                    continue
                unknown = True
            elif base in symbols and exponent.is_Integer and exponent > 0:
                powers[symbols[base]] = powers.get(symbols[base], 0) + int(exponent)
            elif exponent == -1 and isinstance(base, sp.Add) and len(base.free_symbols) == 1:
                symbol = next(iter(base.free_symbols))
                if base.is_polynomial(symbol) and sp.degree(base, symbol) == 1:
                    inverses.append(symbols[symbol])
                else:
                    unknown = True
            else:
                unknown = True
        for name in inverses:
            if powers.get(name, 0) > 0:
                powers[name] -= 1
                if not powers[name]:
                    del powers[name]
                powers[f"sat({name})"] = powers.get(f"sat({name})", 0) + 1
            else:
                unknown = True
        out.add("other" if unknown else signature_from_powers(powers))
    return out

"""Sparse Identification of Nonlinear Dynamics (Brunton et al., 2016) via PySINDy.

The candidate library is polynomial.  Sparsity comes from PySINDy's sequentially
thresholded least squares (STLSQ); the threshold is chosen by BIC and uncertainty
from bootstrap refits (in the spirit of Ensemble-SINDy, Fasel et al., 2022).
"""

from __future__ import annotations

import warnings

import numpy as np
from pysindy.optimizers import STLSQ

from ..expressions import SparseModel, design_matrix, information_criterion, polynomial_terms, solve_linear

THRESHOLDS = (0.001, 0.003, 0.008, 0.02, 0.05, 0.12)


def stlsq_support(theta: np.ndarray, y: np.ndarray, threshold: float) -> np.ndarray:
    """Boolean support chosen by PySINDy's STLSQ on unit-normalised columns and target."""
    scale = np.linalg.norm(theta, axis=0)
    scale[scale == 0] = 1.0
    target = y / max(np.linalg.norm(y), 1e-30)
    optimiser = STLSQ(threshold=threshold, alpha=1e-10, max_iter=25)
    with warnings.catch_warnings():  # STLSQ warns when a threshold removes every term
        warnings.simplefilter("ignore")
        optimiser.fit(theta / scale, target[:, None])
    return np.abs(np.ravel(optimiser.coef_)) > 0


def fit_sindy(x: np.ndarray, y: np.ndarray, degree: int, threshold: float | None = None) -> SparseModel:
    terms = polynomial_terms(x.shape[1], degree)
    theta = design_matrix(terms, x)
    limit = max(y.size // 2, 1)
    best: tuple[float, SparseModel] | None = None
    for lam in (threshold,) if threshold is not None else THRESHOLDS:
        support = stlsq_support(theta, y, lam)
        index = np.flatnonzero(support)
        if index.size > limit:
            # A library with about as many terms as observations fits anything, and BIC then
            # rewards it without limit: keep only the strongest half as many terms as data.
            strength = np.abs(solve_linear(theta[:, index], y)) * np.linalg.norm(theta[:, index], axis=0)
            index = np.sort(index[np.argsort(-strength)[:limit]])
        coef = solve_linear(theta[:, index], y)
        residual = y - theta[:, index] @ coef
        score = information_criterion(float(residual @ residual), y.size, index.size)
        if best is None or score < best[0]:
            best = (score, SparseModel([terms[i] for i in index], coef, source=f"sindy threshold={lam:g}"))
    assert best is not None
    return best[1]


def sindy_ensemble(
    x: np.ndarray, y: np.ndarray, degree: int, rng: np.random.Generator, members: int = 24
) -> tuple[SparseModel, list[SparseModel]]:
    """The point model plus bootstrap refits (each re-selects its own terms)."""
    point = fit_sindy(x, y, degree)
    lam = float(point.source.split("=")[1])
    ensemble = []
    for _ in range(members):
        index = rng.integers(0, y.size, y.size)
        ensemble.append(fit_sindy(x[index], y[index], degree, threshold=lam))
    return point, ensemble

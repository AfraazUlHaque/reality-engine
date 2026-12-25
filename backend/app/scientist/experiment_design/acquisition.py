"""Choosing the next experiment.

The score is the expected information gain for Gaussian observation noise,
approximated from the ensemble's disagreement: the mean over an experiment's
inputs of 0.5 * log(1 + epistemic variance / noise variance).  It uses inputs
only (pool-based active learning); outcomes stay hidden until the experiment runs.
"""

from __future__ import annotations

import numpy as np


def information_gain(variance: np.ndarray, noise_var: float) -> float:
    return float(np.mean(0.5 * np.log1p(np.nan_to_num(variance, posinf=1e12) / max(noise_var, 1e-12))))


def select_experiment(predictive, pool_inputs: list[np.ndarray], used: set[int], noise_var: float):
    """Return (index, scores) for the unused experiment with the highest gain.

    ``predictive(x)`` returns the ensemble mean and variance.
    """
    available = [i for i in range(len(pool_inputs)) if i not in used]
    stacked = np.concatenate([pool_inputs[i] for i in available])
    _, variance = predictive(stacked)
    scores = np.full(len(pool_inputs), np.nan)
    start = 0
    for i in available:
        n = pool_inputs[i].shape[0]
        scores[i] = information_gain(variance[start : start + n], noise_var)
        start += n
    return int(np.nanargmax(scores)), scores

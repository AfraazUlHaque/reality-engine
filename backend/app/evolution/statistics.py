"""Population metrics.  Every number here is computed from simulation state."""

from __future__ import annotations

import numpy as np


class History:
    """Column-oriented time series that halves its resolution when it grows too long."""

    def __init__(self, limit: int = 3000) -> None:
        self.limit = limit
        self.stride = 1
        self.columns: dict[str, list[float]] = {}
        self._calls = 0

    def append(self, row: dict[str, float]) -> None:
        self._calls += 1
        if (self._calls - 1) % self.stride:
            return
        for key, value in row.items():
            self.columns.setdefault(key, []).append(value)
        if len(self.columns.get("step", [])) >= self.limit:
            self.columns = {k: v[::2] for k, v in self.columns.items()}
            self.stride *= 2

    def as_dict(self, max_points: int | None = None) -> dict[str, list[float]]:
        n = len(self.columns.get("step", []))
        if not max_points or n <= max_points:
            return {k: list(v) for k, v in self.columns.items()}
        keep = np.unique(np.linspace(0, n - 1, max_points).astype(int))
        return {k: [v[i] for i in keep] for k, v in self.columns.items()}


def shannon(counts: np.ndarray) -> float:
    """Shannon diversity index (natural log) of group sizes."""
    counts = np.asarray(counts, dtype=float)
    counts = counts[counts > 0]
    if counts.size == 0:
        return 0.0
    p = counts / counts.sum()
    return float(-(p * np.log(p)).sum())


def body_descriptors(bodies: np.ndarray) -> np.ndarray:
    """Shape and colour descriptors of each (N, P, P, C) body.

    Columns: area, radius of gyration, elongation, hollowness, mean red, green, blue.
    """
    n, p = bodies.shape[0], bodies.shape[1]
    if n == 0:
        return np.zeros((0, 7))
    alpha = np.clip(bodies[..., 3], 0.0, 1.0).astype(float)
    area = alpha.sum(axis=(1, 2))
    safe = np.maximum(area, 1e-6)
    coord = np.arange(p) - (p - 1) / 2
    cx = (alpha * coord[None, None, :]).sum(axis=(1, 2)) / safe
    cy = (alpha * coord[None, :, None]).sum(axis=(1, 2)) / safe
    dx = coord[None, None, :] - cx[:, None, None]
    dy = coord[None, :, None] - cy[:, None, None]
    sxx = (alpha * dx**2).sum(axis=(1, 2)) / safe
    syy = (alpha * dy**2).sum(axis=(1, 2)) / safe
    sxy = (alpha * dx * dy).sum(axis=(1, 2)) / safe
    gyration = np.sqrt(sxx + syy)
    spread = np.sqrt((sxx - syy) ** 2 + 4 * sxy**2)
    elongation = spread / np.maximum(sxx + syy, 1e-6)
    core = (dx**2 + dy**2) <= 9.0
    hollow = 1.0 - (alpha * core).sum(axis=(1, 2)) / np.maximum(core.sum(axis=(1, 2)), 1)
    colour = (np.clip(bodies[..., :3], 0, 1) * alpha[..., None]).sum(axis=(1, 2)) / safe[:, None]
    return np.column_stack([area, gyration, elongation, hollow, colour])


# Typical spread of each descriptor, used to put them on a common scale.
DESCRIPTOR_SCALE = np.array([30.0, 0.8, 0.25, 0.25, 0.2, 0.2, 0.2])


def mean_pairwise_distance(points: np.ndarray) -> float:
    if len(points) < 2:
        return 0.0
    diff = points[:, None, :] - points[None, :, :]
    d = np.sqrt((diff**2).sum(axis=-1))
    return float(d.sum() / (len(points) * (len(points) - 1)))


def kaplan_meier(durations: np.ndarray, observed: np.ndarray) -> tuple[list[float], list[float]]:
    """Survival curve S(t) with right-censoring (living organisms are censored)."""
    durations = np.asarray(durations, dtype=float)
    observed = np.asarray(observed, dtype=bool)
    if durations.size == 0:
        return [0.0], [1.0]
    order = np.argsort(durations)
    durations, observed = durations[order], observed[order]
    times, survival = [0.0], [1.0]
    at_risk, s = durations.size, 1.0
    i = 0
    while i < durations.size:
        t = durations[i]
        deaths = removed = 0
        while i < durations.size and durations[i] == t:
            deaths += int(observed[i])
            removed += 1
            i += 1
        if deaths:
            s *= 1.0 - deaths / at_risk
            times.append(float(t))
            survival.append(float(s))
        at_risk -= removed
    if durations[-1] > times[-1]:
        times.append(float(durations[-1]))
        survival.append(float(s))
    return times, survival

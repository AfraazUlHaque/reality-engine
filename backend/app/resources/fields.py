"""Operations on periodic (toroidal) 2D fields.  Fields are indexed [row (y), column (x)]."""

from __future__ import annotations

import numpy as np


def laplacian(field: np.ndarray, blocked: np.ndarray | None = None) -> np.ndarray:
    """Five-point Laplacian with periodic edges.

    Cells marked in ``blocked`` are walls: nothing flows into or out of them.
    """
    total = np.zeros_like(field)
    open_cell = None if blocked is None else ~blocked
    for axis, shift in ((0, 1), (0, -1), (1, 1), (1, -1)):
        flux = np.roll(field, shift, axis=axis) - field
        if open_cell is not None:
            flux *= np.roll(open_cell, shift, axis=axis) & open_cell
        total += flux
    return total


def bilinear(field: np.ndarray, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Sample ``field`` at continuous positions (cell (i, j) is centred at (j+0.5, i+0.5))."""
    h, w = field.shape
    fx, fy = x - 0.5, y - 0.5
    x0 = np.floor(fx).astype(np.int64)
    y0 = np.floor(fy).astype(np.int64)
    tx, ty = fx - x0, fy - y0
    x0 %= w
    y0 %= h
    x1, y1 = (x0 + 1) % w, (y0 + 1) % h
    top = field[y0, x0] * (1 - tx) + field[y0, x1] * tx
    bottom = field[y1, x0] * (1 - tx) + field[y1, x1] * tx
    return top * (1 - ty) + bottom * ty


def gradient(field: np.ndarray, x: np.ndarray, y: np.ndarray, reach: float = 2.0) -> tuple[np.ndarray, np.ndarray]:
    """Central-difference gradient sensed ``reach`` world units to either side."""
    gx = (bilinear(field, x + reach, y) - bilinear(field, x - reach, y)) / (2 * reach)
    gy = (bilinear(field, x, y + reach) - bilinear(field, x, y - reach)) / (2 * reach)
    return gx, gy


def _periodic_disc(h: int, w: int, cx: float, cy: float, radius: float) -> np.ndarray:
    yy, xx = np.mgrid[0:h, 0:w]
    dx = (xx + 0.5 - cx + w / 2) % w - w / 2
    dy = (yy + 0.5 - cy + h / 2) % h - h / 2
    return dx**2 + dy**2 <= radius**2


def disc(shape: tuple[int, int], cx: float, cy: float, radius: float) -> np.ndarray:
    """Boolean mask of a disc on the torus."""
    return _periodic_disc(shape[0], shape[1], cx, cy, radius)


def initial_resource(
    shape: tuple[int, int], level: float, patches: int, capacity: float, rng: np.random.Generator
) -> np.ndarray:
    """A background level plus Gaussian patches, clipped to the carrying capacity."""
    h, w = shape
    yy, xx = np.mgrid[0:h, 0:w]
    field = np.full(shape, 0.45 * level)
    for _ in range(patches):
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        sigma = rng.uniform(0.06, 0.14) * min(h, w)
        dx = (xx - cx + w / 2) % w - w / 2
        dy = (yy - cy + h / 2) % h - h / 2
        field += rng.uniform(0.5, 1.1) * level * np.exp(-(dx**2 + dy**2) / (2 * sigma**2))
    field += rng.normal(0.0, 0.02, shape)
    return np.clip(field, 0.0, capacity)


def obstacle_mask(shape: tuple[int, int], density: float, rng: np.random.Generator) -> np.ndarray:
    """Random rocky blobs covering roughly ``density`` of the world."""
    h, w = shape
    mask = np.zeros(shape, dtype=bool)
    target = density * h * w
    for _ in range(200):
        if mask.sum() >= target:
            break
        cx, cy = rng.uniform(0, w), rng.uniform(0, h)
        for _ in range(int(rng.integers(2, 6))):  # chain overlapping discs into ridges
            mask |= _periodic_disc(h, w, cx, cy, rng.uniform(1.2, 2.8))
            cx += rng.uniform(-3, 3)
            cy += rng.uniform(-3, 3)
    return mask

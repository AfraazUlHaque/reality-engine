"""Gray-Scott reaction-diffusion (Pearson, "Complex patterns in a simple system", 1993).

    du = Du lap(u) - u v^2 + F (1 - u)
    dv = Dv lap(v) + u v^2 - (F + k) v

A textbook system with known equations.  The Scientist uses it as a positive
control: a method that cannot recover Gray-Scott has no business claiming
anything about the life universe.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..resources.fields import disc, laplacian

PATTERNS: dict[str, dict[str, float]] = {
    "coral": {"feed": 0.0545, "kill": 0.062},
    "mitosis": {"feed": 0.0367, "kill": 0.0649},
    "worms": {"feed": 0.046, "kill": 0.063},
    "spots": {"feed": 0.030, "kill": 0.062},
}
DU, DV = 0.16, 0.08


def gray_scott_rates(
    u: np.ndarray, v: np.ndarray, lap_u: np.ndarray, lap_v: np.ndarray, feed: float, kill: float
) -> tuple[np.ndarray, np.ndarray]:
    reaction = u * v * v
    return DU * lap_u - reaction + feed * (1.0 - u), DV * lap_v + reaction - (feed + kill) * v


class GrayScott:
    """The reaction chamber."""

    kind = "reaction"

    def __init__(self, size: int = 128, pattern: str = "coral", seed: int = 0, seeds: int = 12) -> None:
        if pattern not in PATTERNS:
            raise ValueError(f"unknown pattern '{pattern}' (choose from {', '.join(PATTERNS)})")
        self.size = int(np.clip(size, 32, 256))
        self.pattern = pattern
        self.feed = PATTERNS[pattern]["feed"]
        self.kill = PATTERNS[pattern]["kill"]
        self.rng = np.random.default_rng(seed)
        self.step_count = 0
        self.u = np.ones((self.size, self.size))
        self.v = np.zeros((self.size, self.size))
        for _ in range(seeds):
            x, y = self.rng.uniform(0, self.size, 2)
            self.perturb(x, y, self.rng.uniform(2, 5))

    def perturb(self, x: float, y: float, radius: float = 4.0) -> None:
        area = disc(self.u.shape, x, y, radius)
        self.u[area] = 0.5
        self.v[area] = 0.25 + self.rng.uniform(-0.02, 0.02, int(area.sum()))

    def step(self, ticks: int = 1) -> None:
        for _ in range(ticks):
            du, dv = gray_scott_rates(self.u, self.v, laplacian(self.u), laplacian(self.v), self.feed, self.kill)
            self.u = np.clip(self.u + du, 0.0, 1.5)
            self.v = np.clip(self.v + dv, 0.0, 1.5)
            self.step_count += 1

    def image(self) -> np.ndarray:
        """uint8 (size, size, 2) with u in channel 0 and v (scaled) in channel 1."""
        return np.stack([np.clip(self.u, 0, 1) * 255, np.clip(self.v / 0.45, 0, 1) * 255], axis=-1).astype(np.uint8)

    def summary(self) -> dict[str, Any]:
        return {
            "step": self.step_count,
            "pattern": self.pattern,
            "feed": self.feed,
            "kill": self.kill,
            "mean_u": float(self.u.mean()),
            "mean_v": float(self.v.mean()),
            "coverage": float((self.v > 0.15).mean()),
        }

"""What one discovery run is asked to do.

Kept apart from the pipeline so that a request can be checked, and answered,
without first loading the numerical back ends.
"""

from __future__ import annotations

from dataclasses import dataclass

from .catalog import METHODS, STRATEGIES
from .problems import PROBLEMS, law_overrides

OPENING = 2  # experiments chosen at random before a model can guide anything


@dataclass(frozen=True)
class RunConfig:
    problem: str = "metabolism"
    method: str = "hybrid"
    strategy: str = "active"
    rounds: int = 10
    samples: int = 24
    noise: float = 0.05
    seed: int = 0
    pool_size: int = 120
    neural: bool = True  # hybrid ablation switches
    motifs: bool = True
    genetic: bool = True
    laws: tuple[tuple[str, float], ...] = ()  # coefficients of the universe under study

    def validate(self) -> None:
        if self.problem not in PROBLEMS:
            raise ValueError(f"unknown problem '{self.problem}'")
        if self.method not in METHODS:
            raise ValueError(f"unknown method '{self.method}'")
        if self.strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy '{self.strategy}'")
        if not (OPENING <= self.rounds <= 60 and 4 <= self.samples <= 200):
            raise ValueError("rounds must be 2-60 and samples 4-200")
        if not (0.0 <= self.noise <= 1.0 and self.rounds <= self.pool_size <= 500):
            raise ValueError("noise must be 0-1 and the pool at least as large as the number of rounds")
        if law_overrides(dict(self.laws)) != self.laws:
            raise ValueError("laws must be given in canonical form (use law_overrides)")

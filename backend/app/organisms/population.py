"""Struct-of-arrays storage for living organisms.

Each organism occupies a slot; its body is a CHANNELS-deep cell patch.  Arrays let
the simulator update the whole population with vectorised NumPy.
"""

from __future__ import annotations

import numpy as np

from ..environments.cellular_automata.rules import CHANNELS, PATCH
from .genome import GENOME_LENGTH

BODY_CELL = 0.35  # world units spanned by one body cell at size gene 1.0

_FLOAT_FIELDS = (
    "x",
    "y",
    "vx",
    "vy",
    "energy",
    "mass",
    "intake",
    "pre_damage_mass",
    "lifespan_limit",
)
_INT_FIELDS = ("oid", "age", "generation", "species", "parent", "offspring", "damaged_at", "bitten_at", "bite_ready_at")


class Population:
    def __init__(self, capacity: int) -> None:
        self.capacity = capacity
        self.alive = np.zeros(capacity, dtype=bool)
        for name in _FLOAT_FIELDS:
            setattr(self, name, np.zeros(capacity))
        for name in _INT_FIELDS:
            setattr(self, name, np.zeros(capacity, dtype=np.int64))
        self.genome = np.zeros((capacity, GENOME_LENGTH))
        self.body = np.zeros((capacity, PATCH, PATCH, CHANNELS), dtype=np.float32)

    # Declared for type checkers; assigned dynamically in __init__.
    x: np.ndarray
    y: np.ndarray
    vx: np.ndarray
    vy: np.ndarray
    energy: np.ndarray
    mass: np.ndarray
    intake: np.ndarray
    pre_damage_mass: np.ndarray
    lifespan_limit: np.ndarray
    oid: np.ndarray
    age: np.ndarray
    generation: np.ndarray
    species: np.ndarray
    parent: np.ndarray
    offspring: np.ndarray
    damaged_at: np.ndarray  # tick of the last wound of any kind, 0 once healed
    bitten_at: np.ndarray  # tick of the last bite by another organism
    bite_ready_at: np.ndarray

    @property
    def living(self) -> np.ndarray:
        """Slot indices of living organisms, in slot order."""
        return np.flatnonzero(self.alive)

    @property
    def count(self) -> int:
        return int(self.alive.sum())

    def free_slot(self) -> int | None:
        free = np.flatnonzero(~self.alive)
        return int(free[0]) if free.size else None

    def clear(self, slot: int) -> None:
        self.alive[slot] = False
        self.body[slot] = 0.0

    def resize(self, capacity: int) -> None:
        """Grow (never shrink below the living slots) the storage."""
        if capacity <= self.capacity:
            return
        extra = capacity - self.capacity
        self.alive = np.concatenate([self.alive, np.zeros(extra, dtype=bool)])
        for name in _FLOAT_FIELDS + _INT_FIELDS:
            current = getattr(self, name)
            setattr(self, name, np.concatenate([current, np.zeros(extra, dtype=current.dtype)]))
        self.genome = np.concatenate([self.genome, np.zeros((extra, GENOME_LENGTH))])
        self.body = np.concatenate([self.body, np.zeros((extra, PATCH, PATCH, CHANNELS), dtype=np.float32)])
        self.capacity = capacity

    def body_masses(self, slots: np.ndarray, cell_size: np.ndarray) -> np.ndarray:
        """Mass = summed alpha (clipped to [0, 1]) times the area of a body cell."""
        alpha = np.clip(self.body[slots, :, :, 3], 0.0, 1.0)
        return alpha.sum(axis=(1, 2), dtype=np.float64) * cell_size**2

"""Online species assignment by leader clustering on genetic distance.

A species is defined by its founder's genome.  A newborn joins the nearest species
within ``threshold``, otherwise it founds a new one.  This is an operational
definition for a simulation, not a biological species concept.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from ..environments.cellular_automata.targets import ARCHETYPES
from ..organisms.genome import genetic_distance, genome_hue

_GREEK = tuple("αβγδεζηθικλμνξοπρστυφχψω")


class SpeciesRegistry:
    def __init__(self, threshold: float = 0.8) -> None:
        self.threshold = threshold
        self.species: list[dict[str, Any]] = []
        self.founders = np.zeros((0, 0))
        self._per_archetype: dict[str, int] = {}

    def assign(self, genome: np.ndarray, step: int) -> tuple[int, bool]:
        """Return (species id, is_new)."""
        if self.species:
            distances = genetic_distance(self.founders, genome)
            # Extinct species cannot be re-joined.
            alive = np.array([s["extinct_at"] is None for s in self.species])
            distances = np.where(alive, distances, np.inf)
            best = int(np.argmin(distances))
            if distances[best] < self.threshold:
                return best, False
        archetype = ARCHETYPES[int(np.argmax(genome[: len(ARCHETYPES)]))]
        n = self._per_archetype.get(archetype, 0)
        self._per_archetype[archetype] = n + 1
        suffix = _GREEK[n % len(_GREEK)] + ("" if n < len(_GREEK) else str(n // len(_GREEK) + 1))
        sid = len(self.species)
        self.species.append(
            {
                "id": sid,
                "name": f"{archetype.title()} {suffix}",
                "archetype": archetype,
                "hue": round(genome_hue(genome), 1),
                "founded": step,
                "extinct_at": None,
                "peak": 0,
                "count": 0,
            }
        )
        self.founders = genome[None].copy() if sid == 0 else np.vstack([self.founders, genome])
        return sid, True

    def recount(self, labels: np.ndarray, step: int) -> list[dict[str, Any]]:
        """Update member counts; returns species that just went extinct."""
        counts = np.bincount(labels, minlength=len(self.species)) if labels.size else np.zeros(len(self.species), int)
        extinct = []
        for s in self.species:
            count = int(counts[s["id"]])
            s["count"] = count
            s["peak"] = max(s["peak"], count)
            if count == 0 and s["extinct_at"] is None:
                s["extinct_at"] = step
                extinct.append(s)
        return extinct

    def living(self) -> list[dict[str, Any]]:
        return [s for s in self.species if s["count"] > 0]

    def name(self, sid: int) -> str:
        return self.species[sid]["name"]

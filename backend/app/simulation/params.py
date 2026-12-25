"""Validated, user-editable configuration of a universe, plus named presets."""

from __future__ import annotations

from dataclasses import fields
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from ..environments.cellular_automata.targets import ARCHETYPES
from .laws import Laws

_D = Laws()

# Parameters only read when a world is built; changing them on a running one would do nothing.
STRUCTURAL = (
    "width",
    "height",
    "seed",
    "initial_population",
    "resource_level",
    "resource_patches",
    "founders",
    "obstacle_density",
)


class UniverseParams(BaseModel):
    """Everything that defines a universe.  Same params + same seed = same history."""

    model_config = ConfigDict(extra="forbid")

    # World structure
    seed: int = Field(42, ge=0, le=2**31 - 1)
    width: int = Field(96, ge=48, le=160)
    height: int = Field(96, ge=48, le=160)
    initial_population: int = Field(36, ge=0, le=150)
    population_cap: int = Field(130, ge=1, le=200)
    founders: list[str] = Field(default_factory=lambda: list(ARCHETYPES), min_length=1)
    resource_level: float = Field(0.65, ge=0.0, le=1.5)
    resource_patches: int = Field(7, ge=0, le=30)
    obstacle_density: float = Field(0.015, ge=0.0, le=0.25)

    # Resource ecology (law 1)
    diffusion: float = Field(_D.diffusion, ge=0.0, le=0.24)
    regrowth: float = Field(_D.regrowth, ge=0.0, le=0.2)
    capacity: float = Field(_D.capacity, ge=0.1, le=2.0)
    inflow: float = Field(_D.inflow, ge=0.0, le=0.05)
    consumption: float = Field(_D.consumption, ge=0.0, le=0.12)
    half_saturation: float = Field(_D.half_saturation, ge=0.05, le=2.0)

    # Metabolism (law 2)
    assimilation: float = Field(_D.assimilation, ge=0.0, le=3.0)
    metabolic_rate: float = Field(_D.metabolic_rate, ge=0.0, le=0.08)
    thermal_sensitivity: float = Field(_D.thermal_sensitivity, ge=0.0, le=4.0)
    movement_cost: float = Field(_D.movement_cost, ge=0.0, le=4.0)
    temperature: float = Field(1.0, ge=0.3, le=2.0)
    temperature_gradient: float = Field(0.15, ge=0.0, le=0.6)

    # Locomotion (law 3)
    drag: float = Field(_D.drag, ge=0.02, le=0.9)
    chemotaxis: float = Field(_D.chemotaxis, ge=0.0, le=6.0)
    crowding: float = Field(_D.crowding, ge=0.0, le=1.5)
    movement_noise: float = Field(0.02, ge=0.0, le=0.3)

    # Life cycle and evolution
    reproduction_threshold: float = Field(2.0, ge=0.5, le=10.0)
    maturity_age: int = Field(80, ge=10, le=1000)
    max_age: int = Field(900, ge=100, le=100000)
    mutation_rate: float = Field(0.25, ge=0.0, le=1.0)
    mutation_scale: float = Field(0.12, ge=0.0, le=0.6)
    predation: bool = True

    # Cellular interaction rule (the neural cellular automaton)
    cell_fire_rate: float = Field(0.5, ge=0.05, le=1.0)
    cell_update_gain: float = Field(1.0, ge=0.0, le=1.6)
    cell_noise: float = Field(0.0, ge=0.0, le=0.2)
    neighbourhood_rotation: float = Field(0.0, ge=-180.0, le=180.0)

    def laws(self) -> Laws:
        return Laws(**{f.name: getattr(self, f.name) for f in fields(Laws)})

    def updated(self, changes: dict[str, Any]) -> UniverseParams:
        """A validated copy with ``changes`` applied."""
        return UniverseParams.model_validate({**self.model_dump(), **changes})


PRESETS: dict[str, dict[str, Any]] = {
    "genesis": {
        "label": "Genesis",
        "description": "Balanced ecology. A good first universe.",
        "params": {},
    },
    "abundance": {
        "label": "Abundance",
        "description": "Fast regrowth and rich patches: populations boom and crowd.",
        "params": {"regrowth": 0.045, "inflow": 0.003, "capacity": 1.35, "resource_level": 1.0},
    },
    "scarcity": {
        "label": "Scarcity",
        "description": "Slow regrowth and thin resources: efficiency is everything.",
        "params": {"regrowth": 0.008, "inflow": 0.0008, "resource_level": 0.35},
    },
    "mutagenic": {
        "label": "Mutagenic",
        "description": "Heavy mutation pressure on every birth.",
        "params": {"mutation_rate": 0.85, "mutation_scale": 0.3},
    },
    "scorched": {
        "label": "Scorched",
        "description": "Hot world with expensive metabolism and a strong thermal gradient.",
        "params": {"temperature": 1.35, "temperature_gradient": 0.35},
    },
    "twisted": {
        "label": "Twisted cells",
        "description": "The cellular neighbourhood is rotated, changing how bodies develop.",
        "params": {"neighbourhood_rotation": 35.0},
    },
}


def preset_params(name: str, overrides: dict[str, Any] | None = None) -> UniverseParams:
    if name not in PRESETS:
        raise KeyError(f"unknown preset '{name}' (choose from {', '.join(PRESETS)})")
    return UniverseParams.model_validate({**PRESETS[name]["params"], **(overrides or {})})

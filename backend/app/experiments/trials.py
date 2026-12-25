"""A multiverse trial: rule variants run head-less from the same seeds and compared.

Variants start from the same seed, so they share their initial conditions; their
random streams then diverge as soon as behaviour does.  Several seeds are needed
before a difference between variants means anything.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..simulation.params import preset_params
from ..simulation.universe import Universe

SERIES = (
    "population",
    "species",
    "shannon",
    "morph_diversity",
    "behaviour_diversity",
    "mean_energy",
    "total_biomass",
    "mean_resource",
    "energy_efficiency",
    "mean_generation",
)
ASSAY_TICKS = 150


class Variant(BaseModel):
    model_config = ConfigDict(extra="forbid")

    label: str = Field(min_length=1, max_length=40)
    changes: dict[str, Any] = Field(default_factory=dict)


class TrialConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field("Untitled trial", min_length=1, max_length=80)
    preset: str = "genesis"
    overrides: dict[str, Any] = Field(default_factory=dict)
    variants: list[Variant] = Field(min_length=1, max_length=6)
    seeds: list[int] = Field(default_factory=lambda: [1, 2, 3], min_length=1, max_length=8)
    ticks: int = Field(1000, ge=100, le=6000)
    regeneration_assay: bool = True

    @model_validator(mode="after")
    def _check(self) -> TrialConfig:
        if len({v.label for v in self.variants}) != len(self.variants):
            raise ValueError("variant labels must be distinct")
        if len(set(self.seeds)) != len(self.seeds):
            raise ValueError("seeds must be distinct")
        for variant in self.variants:
            for seed in self.seeds:
                preset_params(self.preset, {**self.overrides, **variant.changes, "seed": seed})
        return self


def regeneration_assay(universe: Universe, seed: int, subjects: int = 12, ticks: int = ASSAY_TICKS) -> dict[str, Any]:
    """Wound organisms in a copy of the universe and measure who regrows to 90% of their mass."""
    twin = universe.clone()
    pop = twin.pop
    living = pop.living
    mature = living[pop.age[living] >= twin.params.maturity_age]
    candidates = mature if mature.size else living
    if candidates.size == 0:
        return {"wounded": 0, "recovered": 0, "success": None, "median_ticks": None}
    rng = np.random.default_rng(seed)
    chosen = rng.choice(candidates, min(subjects, candidates.size), replace=False)
    ids = [int(pop.oid[s]) for s in chosen]
    before = {int(pop.oid[s]): float(pop.mass[s]) for s in chosen}
    for oid in ids:
        twin.intervene("damage", organism_id=oid)

    times: dict[int, int] = {}
    for tick in range(1, ticks + 1):
        twin.step()
        if tick <= 8:  # too early for any regrowth; matches the live bookkeeping
            continue
        for oid in ids:
            found = np.flatnonzero(pop.alive & (pop.oid == oid))
            if oid not in times and found.size and pop.mass[found[0]] >= 0.9 * before[oid]:
                times[oid] = tick
    return {
        "wounded": len(ids),
        "recovered": len(times),
        "success": len(times) / len(ids),
        "median_ticks": float(np.median(list(times.values()))) if times else None,
    }


def _measure(universe: Universe, history: dict[str, list[float]]) -> dict[str, float | int | bool | None]:
    half = len(history["step"]) // 2

    def late(key: str) -> float:
        return float(np.mean(history[key][half:]))

    population = np.array(history["population"][half:], dtype=float)
    survival = universe.survival()
    below = [t for t, s in zip(survival["time"], survival["survival"], strict=True) if s <= 0.5]
    return {
        "population_final": universe.pop.count,
        "population_mean": late("population"),
        "population_cv": float(population.std() / population.mean()) if population.mean() > 0 else None,
        "extinct": universe.pop.count == 0,
        "species_final": int(history["species"][-1]),
        "shannon": late("shannon"),
        "morph_diversity": late("morph_diversity"),
        "behaviour_diversity": late("behaviour_diversity"),
        "energy_efficiency": late("energy_efficiency"),
        "max_generation": int(max(history["max_generation"])),
        "births": universe.totals["births"],
        "deaths": universe.totals["deaths"],
        "median_lifespan": below[0] if below else None,
    }


def _aggregate(universes: list[dict[str, Any]]) -> dict[str, Any]:
    keys = [k for k in universes[0]["metrics"] if k != "extinct"]
    metrics = {}
    for key in keys:
        values = [u["metrics"][key] for u in universes if u["metrics"][key] is not None]
        metrics[key] = (
            {"mean": float(np.mean(values)), "std": float(np.std(values, ddof=1)) if len(values) > 1 else 0.0}
            if values
            else {"mean": None, "std": None}
        )
    steps = universes[0]["history"]["step"]
    series = {}
    for key in SERIES:
        stack = np.array([u["history"][key] for u in universes], dtype=float)
        series[key] = {"mean": stack.mean(axis=0), "low": stack.min(axis=0), "high": stack.max(axis=0)}
    return {
        "metrics": metrics,
        "extinctions": sum(u["metrics"]["extinct"] for u in universes),
        "steps": steps,
        "series": series,
    }


def run_trial(
    config: TrialConfig,
    progress: Callable[[dict[str, Any]], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    total = len(config.variants) * len(config.seeds)
    finished: dict[str, list[dict[str, Any]]] = {v.label: [] for v in config.variants}
    done = 0
    for seed in config.seeds:  # seed-first, so a cancelled trial still compares every variant
        for variant in config.variants:
            if cancelled and cancelled():
                break
            params = preset_params(config.preset, {**config.overrides, **variant.changes, "seed": seed})
            universe = Universe(params)
            while universe.step_count < config.ticks:
                if cancelled and cancelled():
                    break
                universe.step(min(25, config.ticks - universe.step_count))
                if progress:
                    progress(
                        {
                            "done": done,
                            "total": total,
                            "current": {"variant": variant.label, "seed": seed, "tick": universe.step_count},
                        }
                    )
            if universe.step_count < config.ticks:
                break
            history = universe.history.as_dict(200)
            entry = {"seed": seed, "metrics": _measure(universe, history), "history": history}
            if config.regeneration_assay:
                assay = regeneration_assay(universe, seed)
                entry["assay"] = assay
                entry["metrics"]["regeneration_success"] = assay["success"]
                entry["metrics"]["regeneration_ticks"] = assay["median_ticks"]
            finished[variant.label].append(entry)
            done += 1
    return {
        "config": config.model_dump(),
        "planned_universes": total,
        "completed_universes": done,
        "variants": [
            {
                "label": v.label,
                "changes": v.changes,
                "universes": [{k: u[k] for k in ("seed", "metrics", "assay") if k in u} for u in finished[v.label]],
                **(_aggregate(finished[v.label]) if finished[v.label] else {}),
            }
            for v in config.variants
        ],
    }

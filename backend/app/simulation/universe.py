"""The world: a resource field, neural-cellular organisms and the passage of time.

One call to :meth:`Universe.step` performs, in order: cellular development,
feeding and the resource update (law 1), metabolism (law 2), locomotion (law 3),
predation, death, reproduction and bookkeeping.  All randomness comes from one
seeded generator, so a universe is reproducible from its parameters plus the
ordered list of interventions applied to it.
"""

from __future__ import annotations

import copy
import hashlib
from collections import deque
from functools import lru_cache
from typing import Any

import numpy as np

from ..environments.cellular_automata.rules import CHANNELS, PATCH, NeuralCA, load_default_nca, seed_states
from ..environments.cellular_automata.targets import ARCHETYPES
from ..evolution.lineage import Lineage
from ..evolution.species import SpeciesRegistry
from ..evolution.statistics import (
    DESCRIPTOR_SCALE,
    History,
    body_descriptors,
    kaplan_meier,
    mean_pairwise_distance,
    shannon,
)
from ..organisms.genome import TRAIT_INDEX, clip_genome, describe, genome_hue, mutate, random_genome
from ..organisms.population import BODY_CELL, Population
from ..resources.fields import bilinear, disc, gradient, initial_resource, laplacian, obstacle_mask
from .laws import energy_rate, feeding_rate, resource_rate, velocity_rate
from .params import STRUCTURAL, UniverseParams

N_MORPH = len(ARCHETYPES)
ADULT_CELLS = 100.0  # typical alpha-sum of a grown body, used for health and maturity
BODY_UPDATE_INTERVAL = 2  # each body develops every other tick (half the population per tick)
MAX_SPEED = 1.5
STORAGE_PER_MASS = 8.0
_OFFSETS = np.arange(PATCH) - PATCH // 2


@lru_cache(maxsize=16)
def _adult_bodies(rotation: float, gain: float, fire_rate: float, weights_id: int) -> np.ndarray:
    """One grown body per archetype, used to start universes with adults."""
    nca = load_default_nca()
    states = seed_states(N_MORPH)
    genes = np.eye(N_MORPH, dtype=np.float32)
    rng = np.random.default_rng(1234)
    for _ in range(96):
        states = nca.step(states, genes, rng, fire_rate=fire_rate, gain=gain, rotation=rotation)
    states.setflags(write=False)
    return states


class Universe:
    """A self-contained artificial world."""

    kind = "life"

    def __init__(self, params: UniverseParams | None = None, nca: NeuralCA | None = None) -> None:
        self.params = params or UniverseParams()
        p = self.params
        self.nca = nca or load_default_nca()
        self.rng = np.random.default_rng(p.seed)
        self.step_count = 0
        self.next_id = 1

        shape = (p.height, p.width)
        self.obstacles = obstacle_mask(shape, p.obstacle_density, self.rng)
        self.resource = initial_resource(shape, p.resource_level, p.resource_patches, p.capacity, self.rng)
        self.resource[self.obstacles] = 0.0
        self.biomass = np.zeros(shape)

        self.pop = Population(p.population_cap)
        self.lineage = Lineage()
        self.species = SpeciesRegistry()
        self.history = History()
        self.events: deque[dict[str, Any]] = deque(maxlen=300)
        self.event_seq = 0
        self.interactions: dict[int, deque[dict[str, Any]]] = {}
        self.disturbances: list[dict[str, Any]] = []
        self.lifespans: deque[int] = deque(maxlen=4000)
        self.transitions: dict[str, dict[str, np.ndarray]] = {}
        self.totals = dict.fromkeys(
            (
                "births",
                "deaths",
                "starvation",
                "old_age",
                "predation",
                "development",
                "disturbance",
                "bites",
                "regeneration_success",
                "regeneration_failure",
                "mutations",
                "speciations",
                "extinctions",
            ),
            0,
        )
        self._max_generation_seen = 0
        self._morph_diversity = 0.0
        self._populate()
        self._record()

    # ------------------------------------------------------------------ setup

    def _free_position(self) -> tuple[float, float]:
        p = self.params
        for _ in range(100):
            x, y = self.rng.uniform(0, p.width), self.rng.uniform(0, p.height)
            if not self.obstacles[int(y), int(x)]:
                return x, y
        return p.width / 2, p.height / 2

    def _populate(self) -> None:
        p = self.params
        unknown = set(p.founders) - set(ARCHETYPES)
        if unknown:
            raise ValueError(f"unknown founder archetypes: {sorted(unknown)}")
        adults = _adult_bodies(0.0, 1.0, 0.5, id(self.nca))
        count = min(p.initial_population, p.population_cap)
        for i in range(count):
            archetype = ARCHETYPES.index(p.founders[i % len(p.founders)])
            genome = random_genome(self.rng, archetype)
            x, y = self._free_position()
            slot = self.spawn(genome, x, y, energy=0.0, body=adults[archetype], announce=False)
            if slot is None:
                break
            mass = float(self.pop.mass[slot])
            self.pop.energy[slot] = mass * self.rng.uniform(1.2, 2.0)
            self.pop.age[slot] = int(self.rng.integers(0, p.maturity_age * 2))
        self._recount_species()

    def spawn(
        self,
        genome: np.ndarray,
        x: float,
        y: float,
        *,
        energy: float,
        body: np.ndarray | None = None,
        parent: int = 0,
        generation: int = 0,
        mutations: list[dict[str, Any]] | None = None,
        announce: bool = True,
    ) -> int | None:
        """Place a new organism; returns its slot, or ``None`` if the world is full."""
        pop = self.pop
        slot = pop.free_slot()
        if slot is None or pop.count >= self.params.population_cap:
            return None
        oid = self.next_id
        self.next_id += 1
        genome = clip_genome(genome)
        species, is_new = self.species.assign(genome, self.step_count)

        pop.alive[slot] = True
        pop.oid[slot] = oid
        pop.genome[slot] = genome
        pop.body[slot] = seed_states(1)[0] if body is None else body
        pop.x[slot], pop.y[slot] = x % self.params.width, y % self.params.height
        pop.vx[slot] = pop.vy[slot] = 0.0
        pop.energy[slot] = energy
        pop.age[slot] = 0
        pop.generation[slot] = generation
        pop.species[slot] = species
        pop.parent[slot] = parent
        pop.offspring[slot] = 0
        pop.damaged_at[slot] = 0
        pop.bitten_at[slot] = 0
        pop.bite_ready_at[slot] = 0
        pop.intake[slot] = 0.0
        pop.lifespan_limit[slot] = self.params.max_age * self.rng.uniform(0.75, 1.25)
        cell = BODY_CELL * genome[TRAIT_INDEX["size"]]
        pop.mass[slot] = float(pop.body_masses(np.array([slot]), np.array([cell]))[0])

        self.lineage.birth(oid, parent, generation, self.step_count, species, self._archetype(genome), mutations or [])
        self.interactions[oid] = deque(maxlen=14)
        if is_new:
            self.totals["speciations"] += 1
            if announce:
                self._event(
                    "speciation",
                    f"New species {self.species.name(species)} founded by organism #{oid}",
                    [oid],
                    x,
                    y,
                    priority=2,
                )
        return slot

    @staticmethod
    def _archetype(genome: np.ndarray) -> str:
        return ARCHETYPES[int(np.argmax(genome[:N_MORPH]))]

    # ------------------------------------------------------------------ helpers

    def _event(
        self, kind: str, message: str, ids: list[int] | None = None, x: float = -1, y: float = -1, priority: int = 1
    ) -> None:
        self.event_seq += 1
        self.events.append(
            {
                "seq": self.event_seq,
                "step": self.step_count,
                "kind": kind,
                "message": message,
                "ids": ids or [],
                "x": round(float(x), 2),
                "y": round(float(y), 2),
                "priority": priority,
            }
        )

    def _note(self, oid: int, text: str) -> None:
        if oid in self.interactions:
            self.interactions[oid].append({"step": self.step_count, "text": text})

    def temperature_at(self, y: np.ndarray) -> np.ndarray:
        """Temperature at height ``y``: base + latitudinal gradient + active heat waves."""
        p = self.params
        offset = sum(d["amount"] for d in self.disturbances if d["kind"] == "heatwave")
        return p.temperature + p.temperature_gradient * np.sin(2 * np.pi * np.asarray(y) / p.height) + offset

    def cell_sizes(self, slots: np.ndarray) -> np.ndarray:
        return BODY_CELL * self.pop.genome[slots, TRAIT_INDEX["size"]]

    def _footprint(self, slots: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """World cell index and biomass of every body cell: two (N, PATCH*PATCH) arrays."""
        p, pop = self.params, self.pop
        cell = self.cell_sizes(slots)
        alpha = np.clip(pop.body[slots, :, :, 3], 0.0, 1.0).astype(float)
        alpha[alpha < 0.05] = 0.0
        offset = _OFFSETS[None, :] * cell[:, None]
        columns = np.floor(pop.x[slots][:, None] + offset).astype(np.int64) % p.width
        rows = np.floor(pop.y[slots][:, None] + offset).astype(np.int64) % p.height
        index = rows[:, :, None] * p.width + columns[:, None, :]
        biomass = alpha * (cell**2)[:, None, None]
        shape = (slots.size, PATCH * PATCH)  # explicit so an empty world still works
        return index.reshape(shape), biomass.reshape(shape)

    def develop(self, slots: np.ndarray) -> None:
        """One tick of the cellular automaton for the given bodies."""
        if slots.size == 0:
            return
        p, pop = self.params, self.pop
        pop.body[slots] = self.nca.step(
            pop.body[slots],
            pop.genome[slots, :N_MORPH].astype(np.float32),
            self.rng,
            fire_rate=p.cell_fire_rate,
            gain=p.cell_update_gain,
            rotation=float(np.deg2rad(p.neighbourhood_rotation)),
            noise=p.cell_noise,
        )

    # ------------------------------------------------------------------ one tick

    def step(self, ticks: int = 1) -> None:
        for _ in range(ticks):
            self._tick()

    def _tick(self) -> None:
        p, pop = self.params, self.pop
        self.step_count += 1
        t = self.step_count
        self._expire_disturbances()
        laws = p.laws()

        # 1. Development (neural cellular automaton)
        slots = pop.living
        self.develop(slots[slots % BODY_UPDATE_INTERVAL == t % BODY_UPDATE_INTERVAL])

        # 2. Footprints, mass and the biomass field
        index, cells = self._footprint(slots)
        pop.mass[slots] = cells.sum(axis=1)
        self.biomass = np.bincount(index.ravel(), weights=cells.ravel(), minlength=p.width * p.height).reshape(
            p.height, p.width
        )

        # 3. Feeding and the resource field (law 1)
        resource = self.resource
        demand_per_biomass = feeding_rate(resource, laws)
        demand = self.biomass * demand_per_biomass
        scale = np.minimum(1.0, resource / np.maximum(demand, 1e-12))  # cannot eat more than exists
        eaten_per_biomass = demand_per_biomass * scale
        intake = (cells * eaten_per_biomass.ravel()[index]).sum(axis=1)
        pop.intake[slots] = intake

        drought = [d for d in self.disturbances if d["kind"] == "drought"]
        field_laws = laws
        if drought:
            factor = float(np.prod([d["amount"] for d in drought]))
            field_laws = p.model_copy(update={"regrowth": p.regrowth * factor, "inflow": p.inflow * factor}).laws()
        lap = laplacian(resource, self.obstacles)
        change = resource_rate(resource, lap, self.biomass, field_laws) + self.biomass * (
            demand_per_biomass - eaten_per_biomass
        )
        updated = resource + change
        clipped = (updated < 0) | (updated > 2.5)
        updated = np.clip(updated, 0.0, 2.5)
        updated[self.obstacles] = 0.0
        self.resource = updated
        self.transitions["field"] = {
            "resource": resource,
            "laplacian": lap,
            "biomass": self.biomass,
            "change": updated - resource,
            "valid": ~(self.obstacles | clipped | (scale < 1.0)) & (not drought),
        }

        # 4. Metabolism (law 2) and locomotion (law 3), from the state at the start of the tick
        x, y = pop.x[slots].copy(), pop.y[slots].copy()
        vx, vy = pop.vx[slots].copy(), pop.vy[slots].copy()
        grx, gry = gradient(resource, x, y)
        gbx, gby = gradient(self.biomass, x, y)
        temperature = self.temperature_at(y)
        speed = np.hypot(vx, vy)
        mass = pop.mass[slots].copy()
        energy_before = pop.energy[slots].copy()
        energy = energy_before + energy_rate(intake, mass, temperature, speed, laws)
        capacity = STORAGE_PER_MASS * np.maximum(mass, 2.0)
        saturated = energy > capacity
        energy = np.minimum(energy, capacity)
        pop.energy[slots] = energy

        chemo = pop.genome[slots, TRAIT_INDEX["chemosensitivity"]]
        aversion = pop.genome[slots, TRAIT_INDEX["crowd_aversion"]]
        jitter = self.rng.normal(0.0, p.movement_noise, (slots.size, 2))
        nvx = vx + velocity_rate(vx, grx, gbx, chemo, aversion, laws) + jitter[:, 0]
        nvy = vy + velocity_rate(vy, gry, gby, chemo, aversion, laws) + jitter[:, 1]
        new_speed = np.hypot(nvx, nvy)
        limit = np.minimum(1.0, MAX_SPEED / np.maximum(new_speed, 1e-9))
        nvx, nvy = nvx * limit, nvy * limit
        nx, ny = (x + nvx) % p.width, (y + nvy) % p.height
        blocked = self.obstacles[ny.astype(int) % p.height, nx.astype(int) % p.width]
        nx, ny = np.where(blocked, x, nx), np.where(blocked, y, ny)
        pop.vx[slots] = np.where(blocked, -0.5 * nvx, nvx)
        pop.vy[slots] = np.where(blocked, -0.5 * nvy, nvy)
        pop.x[slots], pop.y[slots] = nx, ny

        self.transitions["energy"] = {
            "oid": pop.oid[slots].copy(),
            "intake": intake,
            "mass": mass,
            "temperature": temperature,
            "speed": speed,
            "energy": energy_before,
            "age": pop.age[slots].astype(float),
            "change": energy - energy_before,
            "valid": ~saturated,
        }
        smooth = ~blocked & (limit >= 1.0)
        self.transitions["velocity"] = {
            "velocity": np.concatenate([vx, vy]),
            "resource_gradient": np.concatenate([grx, gry]),
            "biomass_gradient": np.concatenate([gbx, gby]),
            "chemosensitivity": np.concatenate([chemo, chemo]),
            "crowd_aversion": np.concatenate([aversion, aversion]),
            "change": np.concatenate([pop.vx[slots] - vx, pop.vy[slots] - vy]),
            "valid": np.concatenate([smooth, smooth]),
        }

        pop.age[slots] += 1
        if p.predation:
            self._predation(slots)
        self._deaths(t)
        self._reproduction(t)
        self._track_regeneration(t)
        for extinct in self._recount_species():
            self.totals["extinctions"] += 1
            if extinct["peak"] >= 3:
                self._event("extinction", f"Species {extinct['name']} is extinct (peak {extinct['peak']})", priority=2)
        self._record()

    def _recount_species(self) -> list[dict[str, Any]]:
        return self.species.recount(self.pop.species[self.pop.living], self.step_count)

    # ------------------------------------------------------------------ interactions

    def _predation(self, slots: np.ndarray) -> None:
        p, pop = self.params, self.pop
        if slots.size < 2:
            return
        aggression = pop.genome[slots, TRAIT_INDEX["aggression"]]
        hunters = np.flatnonzero((aggression > 0.45) & (pop.bite_ready_at[slots] <= self.step_count))
        if hunters.size == 0:
            return
        radius = np.sqrt(np.maximum(pop.mass[slots], 0.1) / np.pi)
        dx = (pop.x[slots][None, :] - pop.x[slots][hunters][:, None] + p.width / 2) % p.width - p.width / 2
        dy = (pop.y[slots][None, :] - pop.y[slots][hunters][:, None] + p.height / 2) % p.height - p.height / 2
        distance = np.hypot(dx, dy)
        reach = 0.85 * (radius[hunters][:, None] + radius[None, :])
        prey_ok = pop.mass[slots][hunters][:, None] > 1.15 * pop.mass[slots][None, :]
        contact = (distance < reach) & prey_ok
        for row, h in enumerate(hunters):
            victims = np.flatnonzero(contact[row])
            if victims.size == 0 or self.rng.random() > 0.2 * aggression[h]:
                continue
            v = victims[int(np.argmin(distance[row, victims]))]
            attacker, victim = int(slots[h]), int(slots[v])
            d = max(float(distance[row, v]), 1e-6)
            self._bite(attacker, victim, (-dx[row, v] / d, -dy[row, v] / d))

    def _bite(self, attacker: int, victim: int, direction: tuple[float, float]) -> None:
        pop = self.pop
        cell = float(self.cell_sizes(np.array([victim]))[0])
        reach = np.sqrt(max(pop.mass[victim], 0.1) / np.pi) / cell  # body radius in cells
        before = float(pop.body_masses(np.array([victim]), np.array([cell]))[0])
        self._cut(victim, direction[0] * reach, direction[1] * reach, max(3.0, 0.65 * reach))
        removed = max(0.0, before - float(pop.body_masses(np.array([victim]), np.array([cell]))[0]))
        if removed <= 0.05:
            return
        stolen = max(0.0, float(pop.energy[victim])) * min(0.6, removed / max(before, 1e-6))
        pop.energy[victim] -= stolen
        pop.energy[attacker] += stolen + 0.8 * removed
        pop.bite_ready_at[attacker] = self.step_count + 40
        pop.bitten_at[victim] = max(self.step_count, 1)
        self.totals["bites"] += 1
        a, v = int(pop.oid[attacker]), int(pop.oid[victim])
        self._note(a, f"bit #{v}, gaining {stolen + 0.8 * removed:.1f} energy")
        self._note(v, f"bitten by #{a}, lost {removed / max(before, 1e-6):.0%} of its body")
        self._event("predation", f"#{a} took a bite out of #{v}", [a, v], pop.x[victim], pop.y[victim])

    def _cut(self, slot: int, offset_x: float, offset_y: float, radius: float) -> None:
        """Erase the cells within ``radius`` of a point given in cells from the body centre."""
        pop = self.pop
        before = float(np.clip(pop.body[slot, :, :, 3], 0, 1).sum()) * float(self.cell_sizes(np.array([slot]))[0]) ** 2
        yy, xx = np.meshgrid(_OFFSETS, _OFFSETS, indexing="ij")
        hit = (xx - offset_x) ** 2 + (yy - offset_y) ** 2 <= radius**2
        pop.body[slot][hit] = 0.0
        if pop.damaged_at[slot] == 0:
            pop.pre_damage_mass[slot] = before
        pop.damaged_at[slot] = max(self.step_count, 1)
        pop.mass[slot] = float(pop.body_masses(np.array([slot]), self.cell_sizes(np.array([slot])))[0])

    # ------------------------------------------------------------------ life cycle

    def kill(self, slot: int, cause: str, message: str | None = None) -> None:
        pop = self.pop
        oid = int(pop.oid[slot])
        self.lineage.death(oid, self.step_count, cause)
        self.lifespans.append(int(pop.age[slot]))
        self.totals["deaths"] += 1
        key = cause.replace(" ", "_")
        if key in self.totals:
            self.totals[key] += 1
        if pop.damaged_at[slot] > 0:
            self.totals["regeneration_failure"] += 1
        self._event("death", message or f"#{oid} died ({cause})", [oid], pop.x[slot], pop.y[slot], priority=0)
        self.interactions.pop(oid, None)
        pop.clear(slot)

    def _deaths(self, t: int) -> None:
        pop = self.pop
        for slot in pop.living:
            if pop.energy[slot] <= 0:
                recently_bitten = pop.bitten_at[slot] > 0 and t - pop.bitten_at[slot] < 30
                self.kill(slot, "predation" if recently_bitten else "starvation")
            elif pop.age[slot] > pop.lifespan_limit[slot]:
                self.kill(slot, "old age")
            elif pop.mass[slot] < 0.8 and pop.age[slot] > 160:
                self.kill(slot, "development", f"#{int(pop.oid[slot])} failed to keep a viable body")
            elif not np.isfinite(pop.energy[slot] + pop.x[slot] + pop.y[slot]):
                self.kill(slot, "development")

    def reproduction_need(self, slot: int) -> float:
        p = self.params
        fertility = self.pop.genome[slot, TRAIT_INDEX["fertility"]]
        return float(p.reproduction_threshold * fertility * max(self.pop.mass[slot], 6.0))

    def _reproduction(self, t: int) -> None:
        p, pop = self.params, self.pop
        slots = pop.living
        if slots.size == 0:
            return
        adult = ADULT_CELLS * self.cell_sizes(slots) ** 2
        fertility = pop.genome[slots, TRAIT_INDEX["fertility"]]
        need = p.reproduction_threshold * fertility * np.maximum(pop.mass[slots], 6.0)
        mature = (pop.age[slots] >= p.maturity_age) & (pop.mass[slots] >= 0.55 * adult)
        ready = slots[mature & (pop.energy[slots] >= need)]
        for slot in self.rng.permutation(ready):
            if pop.count >= p.population_cap:
                break
            genome, mutations = mutate(pop.genome[slot], self.rng, p.mutation_rate, p.mutation_scale)
            angle, reach = self.rng.uniform(0, 2 * np.pi), self.rng.uniform(2.5, 4.5)
            cx = (pop.x[slot] + reach * np.cos(angle)) % p.width
            cy = (pop.y[slot] + reach * np.sin(angle)) % p.height
            if self.obstacles[int(cy) % p.height, int(cx) % p.width]:
                cx, cy = pop.x[slot], pop.y[slot]
            stored = float(pop.energy[slot])
            parent_id = int(pop.oid[slot])
            child = self.spawn(
                genome,
                cx,
                cy,
                energy=0.4 * stored,
                parent=parent_id,
                generation=int(pop.generation[slot]) + 1,
                mutations=mutations,
            )
            if child is None:
                break
            pop.energy[slot] = 0.45 * stored  # the remaining 15% is the cost of reproduction
            pop.offspring[slot] += 1
            child_id = int(pop.oid[child])
            self.totals["births"] += 1
            self.totals["mutations"] += len(mutations)
            self._note(parent_id, f"produced offspring #{child_id}")
            self._note(child_id, f"born from #{parent_id} as a single seed cell")
            changed = f", {len(mutations)} gene(s) mutated" if mutations else ""
            message = f"#{child_id} born to #{parent_id}{changed}"
            self._event("birth", message, [child_id, parent_id], cx, cy, priority=0)
            generation = int(pop.generation[child])
            if generation > self._max_generation_seen:
                self._max_generation_seen = generation
                if generation % 5 == 0:
                    self._event("milestone", f"Generation {generation} reached", [child_id], cx, cy, priority=2)

    def _track_regeneration(self, t: int) -> None:
        pop = self.pop
        for slot in np.flatnonzero(pop.alive & (pop.damaged_at > 0)):
            elapsed = t - pop.damaged_at[slot]
            oid = int(pop.oid[slot])
            if elapsed > 8 and pop.mass[slot] >= 0.9 * pop.pre_damage_mass[slot]:
                pop.damaged_at[slot] = 0
                self.totals["regeneration_success"] += 1
                self._note(oid, f"regrew to 90% of its former mass in {elapsed} ticks")
                self._event("regeneration", f"#{oid} regenerated in {elapsed} ticks", [oid], pop.x[slot], pop.y[slot])
            elif elapsed > 300:
                pop.damaged_at[slot] = 0
                self.totals["regeneration_failure"] += 1
                self._note(oid, "did not recover its former mass")

    # ------------------------------------------------------------------ disturbances

    def _expire_disturbances(self) -> None:
        for d in self.disturbances:
            if d["until"] == self.step_count:
                self._event("disturbance", f"The {d['kind']} has ended", priority=2)
        self.disturbances = [d for d in self.disturbances if d["until"] > self.step_count]

    def intervene(
        self,
        kind: str,
        x: float = 0.0,
        y: float = 0.0,
        radius: float = 8.0,
        organism_id: int | None = None,
        archetype: str | None = None,
    ) -> dict[str, Any]:
        """Apply an external perturbation between ticks."""
        p, pop = self.params, self.pop
        shape = (p.height, p.width)
        radius = float(np.clip(radius, 1.0, min(shape) / 2))
        slots = pop.living
        dx = (pop.x[slots] - x + p.width / 2) % p.width - p.width / 2
        dy = (pop.y[slots] - y + p.height / 2) % p.height - p.height / 2
        distance = np.hypot(dx, dy)
        affected = 0

        if kind == "meteor":
            area = disc(shape, x, y, radius)
            self.resource[area] *= 0.05
            for i, slot in enumerate(slots):
                if distance[i] < radius * 0.55:
                    self.kill(slot, "disturbance", f"#{int(pop.oid[slot])} was destroyed by a meteor")
                    affected += 1
                elif distance[i] < radius * 1.3:
                    d = max(float(distance[i]), 1e-6)
                    self._cut(int(slot), -dx[i] / d * 5.0, -dy[i] / d * 5.0, 5.0)
                    self._note(int(pop.oid[slot]), "was torn by a meteor blast")
                    affected += 1
            self._event("disturbance", f"Meteor strike affected {affected} organisms", x=x, y=y, priority=2)
        elif kind == "bloom":
            area = disc(shape, x, y, radius) & ~self.obstacles
            self.resource[area] = np.minimum(self.resource[area] + 0.8, p.capacity * 1.3)
            self._event("disturbance", "Resource bloom", x=x, y=y, priority=2)
        elif kind == "drought":
            self.disturbances.append({"kind": "drought", "amount": 0.1, "until": self.step_count + 400})
            self._event("disturbance", "Drought began: regrowth cut to 10% for 400 ticks", priority=2)
        elif kind == "heatwave":
            self.disturbances.append({"kind": "heatwave", "amount": 0.4, "until": self.step_count + 300})
            self._event("disturbance", "Heat wave began: +0.4 temperature for 300 ticks", priority=2)
        elif kind == "wall":
            area = disc(shape, x, y, radius)
            self.obstacles |= area
            self.resource[area] = 0.0
            for i, slot in enumerate(slots):  # push trapped organisms to the rim
                if distance[i] <= radius + 1:
                    d = max(float(distance[i]), 1e-6)
                    ux, uy = (dx[i] / d, dy[i] / d) if distance[i] > 1e-3 else (1.0, 0.0)
                    pop.x[slot] = (x + ux * (radius + 1.5)) % p.width
                    pop.y[slot] = (y + uy * (radius + 1.5)) % p.height
            self._event("disturbance", "A rock barrier appeared", x=x, y=y, priority=2)
        elif kind == "erase":
            area = disc(shape, x, y, radius)
            affected = int((self.obstacles & area).sum())
            self.obstacles &= ~area
        elif kind == "damage":
            slot = self._pick(organism_id, distance, slots, radius)
            if slot is None:
                raise ValueError("no organism to damage there")
            angle = self.rng.uniform(0, 2 * np.pi)
            self._cut(slot, 4.5 * np.cos(angle), 4.5 * np.sin(angle), 6.0)
            oid = int(pop.oid[slot])
            affected = 1
            self._note(oid, "was wounded by the experimenter")
            self._event("disturbance", f"#{oid} was wounded", [oid], pop.x[slot], pop.y[slot], priority=2)
        elif kind == "spawn":
            name = archetype or ARCHETYPES[int(self.rng.integers(N_MORPH))]
            if name not in ARCHETYPES:
                raise ValueError(f"unknown archetype '{name}'")
            genome = random_genome(self.rng, ARCHETYPES.index(name))
            slot = self.spawn(genome, x, y, energy=12.0)
            if slot is None:
                raise ValueError("the universe is at its population cap")
            affected = 1
            oid = int(pop.oid[slot])
            self._event("disturbance", f"Seeded a {name} as #{oid}", [oid], x, y, priority=2)
        elif kind == "cull":
            for slot in slots:
                if self.rng.random() < 0.5:
                    self.kill(slot, "disturbance")
                    affected += 1
            self._event("disturbance", f"A plague removed {affected} organisms", priority=2)
        else:
            raise ValueError(f"unknown intervention '{kind}'")
        self._recount_species()
        return {"kind": kind, "affected": affected}

    def _pick(self, organism_id: int | None, distance: np.ndarray, slots: np.ndarray, radius: float) -> int | None:
        if organism_id is not None:
            found = np.flatnonzero(self.pop.alive & (self.pop.oid == organism_id))
            return int(found[0]) if found.size else None
        if slots.size == 0 or distance.min() > radius:
            return None
        return int(slots[int(np.argmin(distance))])

    # ------------------------------------------------------------------ parameters and copies

    def set_params(self, changes: dict[str, Any]) -> None:
        fixed = [k for k in changes if k in STRUCTURAL and changes[k] != getattr(self.params, k)]
        if fixed:
            raise ValueError(f"cannot change structural parameters of a running universe: {', '.join(fixed)}")
        self.params = self.params.updated(changes)
        self.pop.resize(self.params.population_cap)

    def clone(self, changes: dict[str, Any] | None = None) -> Universe:
        """An exact copy (including random state), optionally under different rules."""
        twin = copy.deepcopy(self)
        if changes:
            twin.set_params(changes)
        return twin

    def state_hash(self) -> str:
        slots = self.pop.living
        digest = hashlib.sha256()
        for array in (
            self.pop.oid[slots],
            self.pop.x[slots],
            self.pop.y[slots],
            self.pop.energy[slots],
            self.pop.body[slots],
            self.resource,
        ):
            digest.update(np.ascontiguousarray(array).tobytes())
        return digest.hexdigest()

    # ------------------------------------------------------------------ measurement

    def _record(self) -> None:
        pop, t = self.pop, self.step_count
        slots = pop.living
        n = slots.size
        if t % 10 == 0 or t == 0:
            descriptors = body_descriptors(pop.body[slots]) / DESCRIPTOR_SCALE
            self._morph_diversity = mean_pairwise_distance(descriptors)

        def mean(values: np.ndarray) -> float:
            return float(values.mean()) if n else 0.0

        genome = pop.genome[slots]
        counts = np.bincount(pop.species[slots]) if n else np.zeros(0)
        mass = pop.mass[slots]
        speed = np.hypot(pop.vx[slots], pop.vy[slots])
        temperature = self.temperature_at(pop.y[slots])
        laws = self.params.laws()
        cost = -energy_rate(np.zeros(n), mass, temperature, speed, laws)
        gain = laws.assimilation * pop.intake[slots]
        self.history.append(
            {
                "step": t,
                "population": n,
                "births": self.totals["births"],
                "deaths": self.totals["deaths"],
                "species": int((counts > 0).sum()),
                "shannon": shannon(counts),
                "morph_diversity": self._morph_diversity,
                "behaviour_diversity": float(speed.std()) if n else 0.0,
                "mean_speed": mean(speed),
                "mean_energy": mean(pop.energy[slots]),
                "mean_mass": mean(mass),
                "total_biomass": float(mass.sum()),
                "mean_resource": float(self.resource[~self.obstacles].mean()),
                "energy_efficiency": float(gain.sum() / cost.sum()) if n and cost.sum() > 0 else 0.0,
                "mean_generation": mean(pop.generation[slots].astype(float)),
                "max_generation": int(pop.generation[slots].max()) if n else 0,
                "size": mean(genome[:, TRAIT_INDEX["size"]]),
                "chemosensitivity": mean(genome[:, TRAIT_INDEX["chemosensitivity"]]),
                "crowd_aversion": mean(genome[:, TRAIT_INDEX["crowd_aversion"]]),
                "aggression": mean(genome[:, TRAIT_INDEX["aggression"]]),
                "fertility": mean(genome[:, TRAIT_INDEX["fertility"]]),
                "bites": self.totals["bites"],
                "regeneration_success": self.totals["regeneration_success"],
                "regeneration_failure": self.totals["regeneration_failure"],
            }
        )

    def summary(self) -> dict[str, Any]:
        row = {k: v[-1] for k, v in self.history.columns.items()}
        row["step"] = self.step_count
        row["population"] = self.pop.count
        return {
            "stats": row,
            "totals": dict(self.totals),
            "species": [s for s in self.species.species if s["count"] > 0],
            "disturbances": [{"kind": d["kind"], "remaining": d["until"] - self.step_count} for d in self.disturbances],
        }

    def survival(self) -> dict[str, list[float]]:
        """Kaplan-Meier curve of organism lifespans; the living are right-censored."""
        dead = np.array(self.lifespans, dtype=float)
        living = self.pop.age[self.pop.living].astype(float)
        times, fraction = kaplan_meier(
            np.concatenate([dead, living]), np.concatenate([np.ones(dead.size, bool), np.zeros(living.size, bool)])
        )
        return {"time": times, "survival": fraction, "deaths": [float(dead.size)]}

    def organisms(self) -> list[dict[str, Any]]:
        """One compact record per living organism, in slot order."""
        pop = self.pop
        out = []
        for slot in pop.living:
            genome = pop.genome[slot]
            out.append(
                {
                    "id": int(pop.oid[slot]),
                    "slot": int(slot),
                    "x": round(float(pop.x[slot]), 3),
                    "y": round(float(pop.y[slot]), 3),
                    "vx": round(float(pop.vx[slot]), 3),
                    "vy": round(float(pop.vy[slot]), 3),
                    "energy": round(float(pop.energy[slot]), 2),
                    "mass": round(float(pop.mass[slot]), 2),
                    "age": int(pop.age[slot]),
                    "generation": int(pop.generation[slot]),
                    "species": int(pop.species[slot]),
                    "hue": round(self.species.species[int(pop.species[slot])]["hue"]),
                    "cell": round(float(BODY_CELL * genome[TRAIT_INDEX["size"]]), 4),
                    "need": round(self.reproduction_need(int(slot)), 2),
                    "offspring": int(pop.offspring[slot]),
                    "aggression": round(float(genome[TRAIT_INDEX["aggression"]]), 2),
                    "healing": bool(pop.damaged_at[slot] > 0),
                }
            )
        return out

    def bodies(self, view: str = "rgba") -> np.ndarray:
        """uint8 (N, PATCH, PATCH, 4) images of living bodies, ordered like :meth:`organisms`."""
        slots = self.pop.living
        body = self.pop.body[slots]
        if view == "hidden":  # three hidden channels as colour, alpha as opacity
            rgb = 0.5 + 0.5 * np.clip(body[..., 4:7], -1, 1)
            alpha = np.clip(body[..., 3:4], 0, 1)
            image = np.concatenate([rgb * alpha, alpha], axis=-1)
        else:
            image = np.clip(body[..., :4], 0, 1)
        return (image * 255.0 + 0.5).astype(np.uint8)

    def inspect(self, oid: int) -> dict[str, Any] | None:
        """Everything known about one organism, living or dead."""
        record = self.lineage.records.get(oid)
        if record is None:
            return None
        pop = self.pop
        ancestors = [
            {k: a[k] for k in ("id", "generation", "born", "died", "species", "archetype", "mutations")}
            for a in self.lineage.ancestors(oid)
        ]
        base = {
            "id": oid,
            "alive": False,
            "species": self.species.species[record["species"]],
            "parent": record["parent"] or None,
            "generation": record["generation"],
            "born": record["born"],
            "died": record["died"],
            "cause": record["cause"],
            "mutations": record["mutations"],
            "children": record["children"],
            "ancestors": ancestors,
        }
        found = np.flatnonzero(pop.alive & (pop.oid == oid))
        if not found.size:
            return base
        slot = int(found[0])
        genome = pop.genome[slot]
        x, y = np.array([pop.x[slot]]), np.array([pop.y[slot]])
        cell = float(self.cell_sizes(np.array([slot]))[0])
        adult = ADULT_CELLS * cell**2
        laws = self.params.laws()
        speed = float(np.hypot(pop.vx[slot], pop.vy[slot]))
        temperature = float(self.temperature_at(y)[0])
        mass, intake = float(pop.mass[slot]), float(pop.intake[slot])
        grx, gry = gradient(self.resource, x, y)
        body = pop.body[slot]
        alive_cells = body[..., 3] > 0.1
        hidden = body[..., 4:CHANNELS][alive_cells]
        return {
            **base,
            "alive": True,
            "x": float(x[0]),
            "y": float(y[0]),
            "age": int(pop.age[slot]),
            "lifespan_limit": int(pop.lifespan_limit[slot]),
            "energy": float(pop.energy[slot]),
            "energy_capacity": STORAGE_PER_MASS * max(mass, 2.0),
            "reproduction_need": self.reproduction_need(slot),
            "mass": mass,
            "health": min(1.0, mass / adult),
            "healing": bool(pop.damaged_at[slot] > 0),
            "speed": speed,
            "intake": intake,
            "genome": describe(genome),
            "hue": genome_hue(genome),
            "fitness": {
                "offspring": int(pop.offspring[slot]),
                "food_per_mass": intake / mass if mass > 0 else 0.0,
                "net_energy_rate": float(
                    energy_rate(np.array(intake), np.array(mass), np.array(temperature), np.array(speed), laws)
                ),
            },
            "sensed": {
                "resource": float(bilinear(self.resource, x, y)[0]),
                "gradient": [float(grx[0]), float(gry[0])],
                "temperature": temperature,
                "biomass": float(bilinear(self.biomass, x, y)[0]),
            },
            "cells": {
                "alive": int(alive_cells.sum()),
                "hidden_mean": [float(v) for v in hidden.mean(axis=0)] if hidden.size else [0.0] * 8,
                "hidden_std": [float(v) for v in hidden.std(axis=0)] if hidden.size else [0.0] * 8,
            },
            "interactions": list(self.interactions.get(oid, [])),
        }

    def body_of(self, oid: int, view: str = "rgba") -> np.ndarray | None:
        found = np.flatnonzero(self.pop.alive & (self.pop.oid == oid))
        if not found.size:
            return None
        body = self.pop.body[int(found[0])]
        if view == "hidden":
            alpha = np.clip(body[..., 3:4], 0, 1)
            image = np.concatenate([(0.5 + 0.5 * np.clip(body[..., 4:7], -1, 1)) * alpha, alpha], axis=-1)
        else:
            image = np.clip(body[..., :4], 0, 1)
        return (image * 255.0 + 0.5).astype(np.uint8)

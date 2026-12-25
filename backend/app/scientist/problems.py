"""The discovery problems: what can be observed, what can be controlled, and the truth.

Each problem exposes

* ``experiment(condition, rng)`` - set up the simulator as requested, run it and
  return what an instrument would record (inputs ``X`` and the measured change ``y``);
* ``passive(seed)`` - observations gathered by watching an undisturbed world;
* ``truth(X)`` - the hidden law, used to build test sets and score discoveries.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import numpy as np

from ..environments.reaction_diffusion import DU, PATTERNS, GrayScott
from ..organisms.genome import TRAIT_INDEX
from ..resources.fields import laplacian
from ..simulation.laws import Laws, energy_rate, resource_rate, velocity_rate
from ..simulation.params import UniverseParams
from ..simulation.universe import Universe

if TYPE_CHECKING:
    import sympy as sp

Condition = dict[str, float]
Data = tuple[np.ndarray, np.ndarray]


@dataclass(frozen=True)
class Variable:
    name: str
    latex: str
    label: str
    nonneg: bool = False


@dataclass(frozen=True)
class Factor:
    """A controllable experimental setting with its training and out-of-range intervals."""

    low: float
    high: float
    ood_low: float | None = None
    ood_high: float | None = None
    integer: bool = False
    label: str = ""


LawOverrides = tuple[tuple[str, float], ...]


@dataclass
class Problem:
    key: str
    title: str
    summary: str
    variables: tuple[Variable, ...]
    target: Variable
    factors: dict[str, Factor]
    truth_latex: str
    truth_expr: sp.Expr
    truth_terms: dict[str, float] = field(default_factory=dict)  # signature -> coefficient
    degree: int = 2  # polynomial degree of the baseline SINDy library
    laws: Laws = field(default_factory=Laws)  # the coefficients of the universe under study

    @property
    def names(self) -> list[str]:
        return [v.name for v in self.variables]

    def sample_condition(self, rng: np.random.Generator, ood: bool = False) -> Condition:
        """A random experimental setup; out-of-distribution setups leave the usual ranges."""
        out: Condition = {}
        for name, f in self.factors.items():
            low, high = f.low, f.high
            if ood and f.ood_low is not None and f.ood_high is not None:
                low, high = f.ood_low, f.ood_high
            value = rng.uniform(low, high)
            out[name] = float(round(value)) if f.integer else float(round(value, 3))
        return out

    # Implemented by subclasses
    def experiment(self, condition: Condition, rng: np.random.Generator) -> Data:
        raise NotImplementedError

    def passive(self, seed: int) -> Data:
        raise NotImplementedError

    def truth(self, x: np.ndarray) -> np.ndarray:
        raise NotImplementedError

    def rollout(self, predict, seed: int) -> float:
        """Long-horizon error: integrate the discovered law and compare with the simulator."""
        raise NotImplementedError


# ---------------------------------------------------------------------- micro universes


def _micro_universe(
    laws: Laws, seed: int, population: int, resource_level: float, patches: int = 4, **params: Any
) -> Universe:
    """A small, closed experimental world: no reproduction, predation or rocks."""
    settings: dict[str, Any] = dict(
        seed=seed,
        width=48,
        height=48,
        initial_population=population,
        population_cap=max(population, 1),
        resource_level=min(resource_level, 1.0),
        resource_patches=patches,
        obstacle_density=0.0,
        predation=False,
        maturity_age=1000,
        max_age=100000,
        temperature_gradient=0.0,
    )
    settings.update(asdict(laws))
    settings.update(params)
    u = Universe(UniverseParams.model_validate(settings))
    if resource_level > 1.0:  # an experimenter may over-fertilise beyond carrying capacity
        u.resource *= resource_level / max(float(u.resource.mean()), 1e-6)
        np.clip(u.resource, 0.0, 2.0, out=u.resource)
    return u


def _kick(u: Universe, rng: np.random.Generator, max_speed: float) -> None:
    slots = u.pop.living
    speed = rng.uniform(0.0, max_speed, slots.size)
    angle = rng.uniform(0.0, 2 * np.pi, slots.size)
    u.pop.vx[slots], u.pop.vy[slots] = speed * np.cos(angle), speed * np.sin(angle)


def _collect(transitions: list[dict[str, np.ndarray]], columns: tuple[str, ...]) -> Data:
    xs, ys = [], []
    for t in transitions:
        valid = t["valid"]
        xs.append(np.column_stack([np.asarray(t[c])[valid] for c in columns]))
        ys.append(np.asarray(t["change"])[valid])
    return np.concatenate(xs), np.concatenate(ys)


# ---------------------------------------------------------------------- metabolism


class Metabolism(Problem):
    _columns = ("intake", "mass", "temperature", "speed", "energy", "age")

    def __init__(self, laws: Laws) -> None:
        import sympy as sp

        F, M, T, s = sp.symbols("F M T s")
        a, b, c, g = laws.assimilation, laws.metabolic_rate, laws.thermal_sensitivity, laws.movement_cost
        super().__init__(
            key="metabolism",
            title="Metabolism: how an organism's energy changes",
            summary="Gain from food minus temperature-dependent upkeep minus the cost of moving.",
            variables=(
                Variable("F", "F", "food eaten this tick", True),
                Variable("M", "M", "body mass", True),
                Variable("T", "T", "temperature", True),
                Variable("s", "s", "speed", True),
                Variable("E", "E", "stored energy", True),
                Variable("A", "A", "age in ticks", True),
            ),
            target=Variable("dE", r"\Delta E", "energy change per tick"),
            factors={
                "temperature": Factor(0.75, 1.25, 1.45, 1.75, label="temperature"),
                "food": Factor(0.05, 1.0, 1.2, 1.5, label="resource level"),
                "size": Factor(0.8, 1.3, 1.15, 1.35, label="body size gene"),
                "speed": Factor(0.0, 0.7, 0.9, 1.4, label="initial speed"),
                "population": Factor(3, 14, 6, 14, integer=True, label="organisms"),
                "energy": Factor(5.0, 60.0, 60.0, 90.0, label="initial energy"),
                "age": Factor(0, 600, 600, 900, integer=True, label="initial age"),
            },
            truth_latex=(rf"\Delta E = {a}\,F - {b}\,M\,e^{{{c}\,(T-1)}} - {g}\,s^2"),
            truth_expr=a * F - b * M * sp.exp(c * (T - 1)) - g * s**2,
            truth_terms={"F": a, "M*exp(T)": -b, "s^2": -g},  # exponential referenced to T = 1
            laws=laws,
        )

    def truth(self, x: np.ndarray) -> np.ndarray:
        return energy_rate(x[:, 0], x[:, 1], x[:, 2], x[:, 3], self.laws)

    def _setup(self, condition: Condition, rng: np.random.Generator) -> Universe:
        u = _micro_universe(
            self.laws,
            int(rng.integers(2**31 - 1)),
            int(condition["population"]),
            condition["food"],
            temperature=float(np.clip(condition["temperature"], 0.3, 2.0)),
        )
        slots = u.pop.living
        n = slots.size
        u.pop.genome[slots, TRAIT_INDEX["size"]] = condition["size"] * rng.uniform(0.92, 1.08, n)
        u.pop.energy[slots] = condition["energy"] * rng.uniform(0.7, 1.3, n)
        u.pop.age[slots] = (condition["age"] * rng.uniform(0.7, 1.3, n)).astype(int)
        _kick(u, rng, condition["speed"])
        return u

    def experiment(self, condition: Condition, rng: np.random.Generator) -> Data:
        u = self._setup(condition, rng)
        records = []
        for _ in range(3):
            u.step()
            records.append(u.transitions["energy"])
        return _collect(records, self._columns)

    def passive(self, seed: int) -> Data:
        return _collect([t["energy"] for t in _natural_history(seed, self.laws)], self._columns)

    def rollout(self, predict, seed: int) -> float:
        rng = np.random.default_rng(seed + 991)
        errors = []
        for _ in range(3):
            u = self._setup(self.sample_condition(rng), rng)
            estimate: dict[int, float] = {}
            actual: dict[int, float] = {}
            for _ in range(60):
                u.step()
                t = u.transitions["energy"]
                x = np.column_stack([t[c] for c in self._columns])
                for i, oid in enumerate(t["oid"]):
                    estimate.setdefault(int(oid), float(t["energy"][i]))
                    x[i, 4] = estimate[int(oid)]  # feed the model its own energy estimate
                step = predict(x)
                for i, oid in enumerate(t["oid"]):
                    estimate[int(oid)] += float(step[i])
                    actual[int(oid)] = float(t["energy"][i] + t["change"][i])
            errors.extend((estimate[k] - actual[k]) ** 2 for k in actual)
        return float(np.sqrt(np.mean(errors)))


# ---------------------------------------------------------------------- resource field


class ResourceField(Problem):
    def __init__(self, laws: Laws) -> None:
        import sympy as sp

        R, L, B = sp.symbols("R L B")
        D, rho, sig, kap, h = (
            laws.diffusion,
            laws.regrowth,
            laws.inflow,
            laws.consumption,
            laws.half_saturation,
        )
        capacity = laws.capacity
        super().__init__(
            key="resource_field",
            title="Ecology: how the resource field changes",
            summary="Diffusion, logistic regrowth, a small inflow and saturating consumption by biomass.",
            variables=(
                Variable("R", "R", "resource in the cell", True),
                Variable("L", r"\nabla^2 R", "Laplacian of the resource"),
                Variable("B", "B", "biomass in the cell", True),
            ),
            target=Variable("dR", r"\Delta R", "resource change per tick"),
            factors={
                "level": Factor(0.05, 1.0, 1.2, 1.7, label="resource level"),
                "patches": Factor(0, 10, 8, 20, integer=True, label="resource patches"),
                "population": Factor(1, 26, 30, 44, integer=True, label="organisms"),
                "crowding": Factor(0.3, 1.0, 0.25, 0.4, label="colony spread"),
            },
            truth_latex=(
                rf"\Delta R = {D}\,\nabla^2 R + {rho}\,R\left(1-\frac{{R}}{{{capacity}}}\right) + {sig}"
                rf" - {kap}\,\frac{{B\,R}}{{{h}+R}}"
            ),
            truth_expr=D * L + rho * R * (1 - R / capacity) + sig - kap * B * R / (h + R),
            truth_terms={"L": D, "R": rho, "R^2": -rho / capacity, "1": sig, "B*sat(R)": -kap},
            degree=3,
            laws=laws,
        )

    def truth(self, x: np.ndarray) -> np.ndarray:
        return resource_rate(x[:, 0], x[:, 1], x[:, 2], self.laws)

    def _setup(self, condition: Condition, rng: np.random.Generator) -> Universe:
        u = _micro_universe(
            self.laws,
            int(rng.integers(2**31 - 1)),
            int(condition["population"]),
            condition["level"],
            patches=int(condition["patches"]),
        )
        slots = u.pop.living
        cx, cy = rng.uniform(0, u.params.width), rng.uniform(0, u.params.height)
        spread = condition["crowding"]  # 1 = scattered, small = one dense colony
        dx = (u.pop.x[slots] - cx + 24) % 48 - 24
        dy = (u.pop.y[slots] - cy + 24) % 48 - 24
        u.pop.x[slots] = (cx + dx * spread) % u.params.width
        u.pop.y[slots] = (cy + dy * spread) % u.params.height
        return u

    def experiment(self, condition: Condition, rng: np.random.Generator) -> Data:
        u = self._setup(condition, rng)
        u.step()
        t = u.transitions["field"]
        valid = t["valid"].ravel()
        biomass = t["biomass"].ravel()
        inhabited = np.flatnonzero(valid & (biomass > 0.02))
        empty = np.flatnonzero(valid & (biomass <= 0.02))
        take = 200
        chosen = np.concatenate(
            [
                rng.choice(inhabited, min(take // 2, inhabited.size), replace=False),
                rng.choice(empty, min(take // 2, empty.size), replace=False),
            ]
        )
        rng.shuffle(chosen)
        x = np.column_stack([t[c].ravel()[chosen] for c in ("resource", "laplacian", "biomass")])
        return x, t["change"].ravel()[chosen]

    def passive(self, seed: int) -> Data:
        rng = np.random.default_rng(seed + 5)
        xs, ys = [], []
        for record in _natural_history(seed, self.laws):
            t = record["field"]
            index = np.flatnonzero(t["valid"].ravel())
            chosen = rng.choice(index, min(80, index.size), replace=False)
            xs.append(np.column_stack([t[c].ravel()[chosen] for c in ("resource", "laplacian", "biomass")]))
            ys.append(t["change"].ravel()[chosen])
        return np.concatenate(xs), np.concatenate(ys)

    def rollout(self, predict, seed: int) -> float:
        rng = np.random.default_rng(seed + 992)
        errors = []
        for _ in range(3):
            u = self._setup(self.sample_condition(rng), rng)
            estimate = u.resource.copy()
            for _ in range(50):
                u.step()
                t = u.transitions["field"]
                x = np.column_stack([estimate.ravel(), laplacian(estimate).ravel(), t["biomass"].ravel()])
                change = np.nan_to_num(predict(x), nan=0.0, posinf=1.0, neginf=-1.0)
                estimate = np.clip(estimate + change.reshape(estimate.shape), 0.0, 2.5)
            errors.append(float(np.mean((estimate - u.resource) ** 2)))
        return float(np.sqrt(np.mean(errors)))


# ---------------------------------------------------------------------- locomotion


class Locomotion(Problem):
    _columns = ("velocity", "resource_gradient", "biomass_gradient", "chemosensitivity", "crowd_aversion")

    def __init__(self, laws: Laws) -> None:
        import sympy as sp

        v, G, H, g, c = sp.symbols("v G H g c")
        lam, chi, mu = laws.drag, laws.chemotaxis, laws.crowding
        super().__init__(
            key="locomotion",
            title="Behaviour: how an organism steers",
            summary="Drag, attraction up resource gradients (gene-scaled) and avoidance of crowding.",
            variables=(
                Variable("v", "v", "velocity along one axis"),
                Variable("G", r"\partial_x R", "resource gradient"),
                Variable("H", r"\partial_x B", "biomass gradient"),
                Variable("g", "g", "chemosensitivity gene", True),
                Variable("c", "c", "crowd-aversion gene", True),
            ),
            target=Variable("dv", r"\Delta v", "velocity change per tick"),
            factors={
                "level": Factor(0.2, 1.0, 1.2, 1.7, label="resource level"),
                "patches": Factor(0, 12, 10, 22, integer=True, label="resource patches"),
                "population": Factor(3, 24, 26, 40, integer=True, label="organisms"),
                "speed": Factor(0.0, 0.6, 0.8, 1.4, label="initial speed"),
                "chemo": Factor(0.3, 2.0, 1.5, 2.0, label="chemosensitivity gene"),
                "aversion": Factor(0.0, 1.5, 1.1, 1.5, label="crowd-aversion gene"),
            },
            truth_latex=rf"\Delta v = -{lam}\,v + {chi}\,g\,\partial_x R - {mu}\,c\,\partial_x B + \xi",
            truth_expr=-lam * v + chi * g * G - mu * c * H,
            truth_terms={"v": -lam, "G*g": chi, "H*c": -mu},
            laws=laws,
        )

    def truth(self, x: np.ndarray) -> np.ndarray:
        return velocity_rate(x[:, 0], x[:, 1], x[:, 2], x[:, 3], x[:, 4], self.laws)

    def _setup(self, condition: Condition, rng: np.random.Generator) -> Universe:
        u = _micro_universe(
            self.laws,
            int(rng.integers(2**31 - 1)),
            int(condition["population"]),
            condition["level"],
            patches=int(condition["patches"]),
        )
        slots = u.pop.living
        n = slots.size
        u.pop.genome[slots, TRAIT_INDEX["chemosensitivity"]] = np.clip(
            condition["chemo"] * rng.uniform(0.6, 1.4, n), 0.3, 2.0
        )
        u.pop.genome[slots, TRAIT_INDEX["crowd_aversion"]] = np.clip(
            condition["aversion"] * rng.uniform(0.6, 1.4, n), 0.0, 1.5
        )
        _kick(u, rng, condition["speed"])
        return u

    def experiment(self, condition: Condition, rng: np.random.Generator) -> Data:
        u = self._setup(condition, rng)
        records = []
        for _ in range(3):
            u.step()
            records.append(u.transitions["velocity"])
        return _collect(records, self._columns)

    def passive(self, seed: int) -> Data:
        return _collect([t["velocity"] for t in _natural_history(seed, self.laws)], self._columns)

    def rollout(self, predict, seed: int) -> float:
        rng = np.random.default_rng(seed + 993)
        errors = []
        for _ in range(3):
            u = self._setup(self.sample_condition(rng), rng)
            u.set_params({"movement_noise": 0.0})  # compare against the deterministic path
            estimate: np.ndarray | None = None
            for _ in range(40):
                u.step()
                t = u.transitions["velocity"]
                x = np.column_stack([t[c] for c in self._columns])
                estimate = x[:, 0].copy() if estimate is None else estimate
                x[:, 0] = estimate
                estimate = np.clip(estimate + np.nan_to_num(predict(x)), -3.0, 3.0)
                actual = t["velocity"] + t["change"]
            errors.append(float(np.mean((estimate - actual) ** 2)))
        return float(np.sqrt(np.mean(errors)))


# ---------------------------------------------------------------------- reaction-diffusion


class ReactionDiffusion(Problem):
    def __init__(self, laws: Laws) -> None:  # Gray-Scott has its own fixed constants
        import sympy as sp

        u, w, L = sp.symbols("u w L")
        feed = PATTERNS["coral"]["feed"]
        super().__init__(
            key="gray_scott",
            title="Positive control: the Gray-Scott substrate equation",
            summary=(
                "A textbook reaction-diffusion law used to check that the methods work at all. Its terms nearly "
                "cancel, so it is only identifiable when measurement noise is about 1% or less."
            ),
            variables=(
                Variable("u", "u", "substrate concentration", True),
                Variable("w", "v", "activator concentration", True),
                Variable("L", r"\nabla^2 u", "Laplacian of the substrate"),
            ),
            target=Variable("du", r"\Delta u", "substrate change per step"),
            # A settled pattern barely changes (the terms cancel), so the chamber is observed while
            # it develops.  The unseen conditions are more and larger spots than any training run.
            factors={
                "warmup": Factor(0, 100, integer=True, label="development time"),
                "seeds": Factor(1, 24, 30, 45, integer=True, label="seeded spots"),
                "radius": Factor(1.5, 6.0, 6.0, 9.0, label="spot radius"),
            },
            truth_latex=rf"\Delta u = {DU}\,\nabla^2 u - u v^2 + {feed}\,(1-u)",
            truth_expr=DU * L - u * w**2 + feed * (1 - u),
            truth_terms={"L": DU, "u*w^2": -1.0, "1": feed, "u": -feed},
            degree=3,
        )

    def truth(self, x: np.ndarray) -> np.ndarray:
        u, v, lap = x[:, 0], x[:, 1], x[:, 2]
        return DU * lap - u * v * v + PATTERNS["coral"]["feed"] * (1.0 - u)

    def _setup(self, condition: Condition, rng: np.random.Generator) -> GrayScott:
        chamber = GrayScott(size=48, pattern="coral", seed=int(rng.integers(2**31 - 1)), seeds=0)
        for _ in range(int(condition["seeds"])):
            x, y = rng.uniform(0, chamber.size, 2)
            chamber.perturb(x, y, condition["radius"])
        chamber.step(int(condition["warmup"]))
        return chamber

    def _observe(self, chamber: GrayScott, rng: np.random.Generator, take: int, *, aimed: bool) -> Data:
        """Record ``take`` cells.  An experimenter aims the instrument: half of them where the
        activator is visibly present, which in a mostly empty dish a random glance would miss."""
        x = np.column_stack([chamber.u.ravel(), chamber.v.ravel(), laplacian(chamber.u).ravel()])
        if aimed:
            active = np.flatnonzero(x[:, 1] > 0.05)
            quiet = np.flatnonzero(x[:, 1] <= 0.05)
            first = rng.choice(active, min(take // 2, active.size), replace=False)
            index = np.concatenate([first, rng.choice(quiet, min(take - first.size, quiet.size), replace=False)])
            rng.shuffle(index)
        else:
            index = rng.choice(x.shape[0], take, replace=False)
        return x[index], self.truth(x[index])

    def experiment(self, condition: Condition, rng: np.random.Generator) -> Data:
        return self._observe(self._setup(condition, rng), rng, 200, aimed=True)

    def passive(self, seed: int) -> Data:
        rng = np.random.default_rng(seed + 6)
        chamber = GrayScott(size=64, pattern="coral", seed=seed)
        xs, ys = [], []
        for _ in range(30):
            chamber.step(40)
            x, y = self._observe(chamber, rng, 80, aimed=False)
            xs.append(x)
            ys.append(y)
        return np.concatenate(xs), np.concatenate(ys)

    def rollout(self, predict, seed: int) -> float:
        rng = np.random.default_rng(seed + 994)
        errors = []
        for _ in range(3):
            condition = self.sample_condition(rng)
            chamber = self._setup({**condition, "warmup": min(condition["warmup"], 600)}, rng)
            estimate = chamber.u.copy()
            for _ in range(100):
                v = chamber.v.copy()
                chamber.step()
                x = np.column_stack([estimate.ravel(), v.ravel(), laplacian(estimate).ravel()])
                change = np.nan_to_num(predict(x), nan=0.0, posinf=1.0, neginf=-1.0)
                estimate = np.clip(estimate + change.reshape(estimate.shape), 0.0, 1.5)
            errors.append(float(np.mean((estimate - chamber.u) ** 2)))
        return float(np.sqrt(np.mean(errors)))


@lru_cache(maxsize=8)
def _natural_history(seed: int, laws: Laws) -> tuple[dict[str, dict[str, np.ndarray]], ...]:
    """Snapshots from watching one undisturbed universe (no interventions)."""
    params = {"seed": seed, "width": 64, "height": 64, "initial_population": 20, "population_cap": 60}
    u = Universe(UniverseParams.model_validate({**params, **asdict(laws)}))
    records = []
    for tick in range(1, 481):
        u.step()
        if tick % 16 == 0:
            records.append({k: dict(v) for k, v in u.transitions.items()})
    return tuple(records)


_BUILDERS = {
    "metabolism": Metabolism,
    "resource_field": ResourceField,
    "locomotion": Locomotion,
    "gray_scott": ReactionDiffusion,
}
LAW_NAMES = tuple(asdict(Laws()))


def law_overrides(changes: dict[str, float] | None) -> LawOverrides:
    """Canonical, validated form of a partial set of coefficients."""
    changes = changes or {}
    unknown = sorted(set(changes) - set(LAW_NAMES))
    if unknown:
        raise ValueError(f"unknown law coefficients: {', '.join(unknown)}")
    UniverseParams.model_validate(changes)  # same bounds as the simulator
    defaults = asdict(Laws())
    return tuple(sorted((k, float(v)) for k, v in changes.items() if float(v) != defaults[k]))


@lru_cache(maxsize=32)
def make_problem(key: str, overrides: LawOverrides = ()) -> Problem:
    if key not in _BUILDERS:
        raise ValueError(f"unknown problem '{key}' (choose from {', '.join(_BUILDERS)})")
    return _BUILDERS[key](Laws(**dict(overrides)))


class _Catalogue(Mapping[str, Problem]):
    """Every problem with its default coefficients, each built on first use."""

    def __getitem__(self, key: str) -> Problem:
        if key not in _BUILDERS:
            raise KeyError(key)
        return make_problem(key)

    def __contains__(self, key: object) -> bool:
        return key in _BUILDERS  # asking whether it exists must not build it

    def __iter__(self) -> Iterator[str]:
        return iter(_BUILDERS)

    def __len__(self) -> int:
        return len(_BUILDERS)


PROBLEMS: Mapping[str, Problem] = _Catalogue()

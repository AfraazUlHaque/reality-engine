"""Heritable traits and how they mutate.

A genome is a flat float vector: six morphology genes (a point on the simplex that
conditions the cellular automaton) followed by physiological and behavioural genes.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from ..environments.cellular_automata.rules import GENES as N_MORPH
from ..environments.cellular_automata.targets import ARCHETYPES


@dataclass(frozen=True)
class Trait:
    name: str
    low: float
    high: float
    description: str


TRAITS = (
    Trait("size", 0.75, 1.35, "Length of one body cell; larger bodies feed and spend more"),
    Trait("chemosensitivity", 0.3, 2.0, "How strongly the organism climbs resource gradients"),
    Trait("crowd_aversion", 0.0, 1.5, "How strongly it moves away from other biomass"),
    Trait("aggression", 0.0, 1.0, "Tendency to bite smaller organisms"),
    Trait("fertility", 0.7, 1.4, "Multiplies the energy needed to reproduce (lower = earlier)"),
)
TRAIT_INDEX = {t.name: N_MORPH + i for i, t in enumerate(TRAITS)}
GENOME_LENGTH = N_MORPH + len(TRAITS)
GENE_NAMES = tuple(f"morph:{a}" for a in ARCHETYPES) + tuple(t.name for t in TRAITS)

_LOW = np.array([t.low for t in TRAITS])
_HIGH = np.array([t.high for t in TRAITS])

# Display hue (degrees) of each archetype, used to colour species.
ARCHETYPE_HUES = np.array([32.0, 192.0, 160.0, 262.0, 345.0, 78.0])


def random_genome(rng: np.random.Generator, archetype: int) -> np.ndarray:
    genome = np.zeros(GENOME_LENGTH)
    genome[archetype] = 1.0
    genome[TRAIT_INDEX["size"]] = rng.uniform(0.9, 1.15)
    genome[TRAIT_INDEX["chemosensitivity"]] = rng.uniform(0.6, 1.5)
    genome[TRAIT_INDEX["crowd_aversion"]] = rng.uniform(0.2, 1.1)
    genome[TRAIT_INDEX["aggression"]] = rng.beta(1.2, 3.0)
    genome[TRAIT_INDEX["fertility"]] = rng.uniform(0.9, 1.15)
    return genome


def mutate(
    genome: np.ndarray, rng: np.random.Generator, rate: float, scale: float
) -> tuple[np.ndarray, list[dict[str, float | str]]]:
    """Child genome plus a log of what changed.

    Each gene group mutates with probability ``rate``; ``scale`` is the step size as
    a fraction of the gene's allowed range.
    """
    child = genome.copy()
    log: list[dict[str, float | str]] = []

    if rng.random() < rate and scale > 0:
        # Move a share of the morphology weight from the dominant plan to another one.
        source = int(np.argmax(child[:N_MORPH]))
        target = int((source + rng.integers(1, N_MORPH)) % N_MORPH)
        amount = min(child[source], abs(rng.normal(0.0, scale * 1.5)))
        if amount > 1e-6:
            child[source] -= amount
            child[target] += amount
            child[:N_MORPH] = child[:N_MORPH] / child[:N_MORPH].sum()
            log.append({"gene": GENE_NAMES[target], "from": float(genome[target]), "to": float(child[target])})

    for i, trait in enumerate(TRAITS):
        if rng.random() < rate and scale > 0:
            j = N_MORPH + i
            step = rng.normal(0.0, scale * (trait.high - trait.low))
            child[j] = float(np.clip(child[j] + step, trait.low, trait.high))
            if abs(child[j] - genome[j]) > 1e-9:
                log.append({"gene": trait.name, "from": float(genome[j]), "to": float(child[j])})
    return child, log


def clip_genome(genome: np.ndarray) -> np.ndarray:
    out = genome.astype(float).copy()
    morph = np.clip(out[:N_MORPH], 0.0, None)
    out[:N_MORPH] = morph / morph.sum() if morph.sum() > 0 else np.eye(N_MORPH)[0]
    out[N_MORPH:] = np.clip(out[N_MORPH:], _LOW, _HIGH)
    return out


def genetic_distance(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """Distance used for species assignment; ``a`` may be a (K, L) stack."""
    morph = np.abs(a[..., :N_MORPH] - b[..., :N_MORPH]).sum(axis=-1)  # 0..2
    traits = np.sqrt((((a[..., N_MORPH:] - b[..., N_MORPH:]) / (_HIGH - _LOW)) ** 2).mean(axis=-1))
    return morph + 1.5 * traits


def genome_hue(genome: np.ndarray) -> float:
    """Circular mean of archetype hues, weighted by the morphology genes."""
    angles = np.deg2rad(ARCHETYPE_HUES)
    w = genome[:N_MORPH]
    return float(np.rad2deg(np.arctan2((w * np.sin(angles)).sum(), (w * np.cos(angles)).sum())) % 360.0)


def describe(genome: np.ndarray) -> dict[str, object]:
    return {
        "morphology": {a: round(float(genome[i]), 3) for i, a in enumerate(ARCHETYPES)},
        **{t.name: round(float(genome[N_MORPH + i]), 3) for i, t in enumerate(TRAITS)},
    }

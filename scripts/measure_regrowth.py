"""How reliably does the trained cell rule regrow a body that loses its right side?

Grows every body plan many times with different random update orders, cuts away the same half-disc the
Laboratory's "Cut off the right side" button removes, and reports how much mass comes back.

Usage:
    python scripts/measure_regrowth.py [--runs 40] [--seed 1]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.environments.cellular_automata.rules import GENES, PATCH, load_default_nca, seed_states
from app.environments.cellular_automata.targets import ARCHETYPES

GROWTH_STEPS = 200
RECOVERY_STEPS = 300  # the window the universe uses to call a wound healed or not
LONG_STEPS = 1200
HEALED = 0.9
OVERGROWN = 1.15


def body_mass(states: np.ndarray) -> np.ndarray:
    return np.clip(states[..., 3], 0, 1).sum((1, 2))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--runs", type=int, default=40, help="runs per body plan")
    parser.add_argument("--seed", type=int, default=1)
    args = parser.parse_args()

    rule = load_default_nca()
    names = [getattr(a, "name", str(a)) for a in ARCHETYPES]
    genes = np.repeat(np.eye(GENES, dtype=np.float32), args.runs, axis=0)
    rng = np.random.default_rng(args.seed)

    states = seed_states(len(genes))
    for _ in range(GROWTH_STEPS):
        states = rule.step(states, genes, rng)
    before = body_mass(states)

    rows, columns = np.mgrid[0:PATCH, 0:PATCH] + 0.5
    states[:, (columns - PATCH) ** 2 + (rows - PATCH / 2) ** 2 <= (PATCH / 2) ** 2] = 0

    reached = np.zeros(len(before), dtype=bool)
    ratios: dict[int, np.ndarray] = {}
    for step in range(1, LONG_STEPS + 1):
        states = rule.step(states, genes, rng)
        ratio = body_mass(states) / before
        if step <= RECOVERY_STEPS:
            reached |= (step > 8) & (ratio >= HEALED)
        if step in (RECOVERY_STEPS, LONG_STEPS):
            ratios[step] = ratio.reshape(GENES, args.runs)

    print(f"{args.runs} runs per body plan, seed {args.seed}")
    print(f"{'':28}" + "".join(f"{name:>10}" for name in names))
    healed = reached.reshape(GENES, args.runs).mean(1)
    print(f"{'reached 90% within 300 steps':28}" + "".join(f"{value:>10.0%}" for value in healed))
    for step, ratio in ratios.items():
        print(f"after {step} steps")
        print(f"{'  below 90% of its mass':28}" + "".join(f"{(row < HEALED).mean():>10.0%}" for row in ratio))
        print(f"{'  above 115% of its mass':28}" + "".join(f"{(row > OVERGROWN).mean():>10.0%}" for row in ratio))
        print(f"{'  median':28}" + "".join(f"{np.median(row):>10.0%}" for row in ratio))
    print(f"all body plans together: {reached.mean():.1%} of {len(reached)} runs reached 90% within 300 steps")


if __name__ == "__main__":
    main()

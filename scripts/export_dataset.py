"""Write the data a discovery run learns from, and the hold-out sets it is scored on, as CSV files.

    python scripts/export_dataset.py metabolism --seed 0 --noise 0.05

Everything comes from the simulator and is reproducible from (problem, seed, noise).
``observations`` holds noisy measurements of pool experiments in a random order (what
random selection sees); ``hold_out_id`` and ``hold_out_ood`` hold noiseless ground
truth inside and outside the usual conditions.
"""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.scientist.problems import PROBLEMS  # noqa: E402


def write(path: Path, header: list[str], columns: list[np.ndarray]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        writer.writerows(zip(*columns, strict=True))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("problem", choices=list(PROBLEMS))
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--noise", type=float, default=0.05)
    parser.add_argument("--experiments", type=int, default=10)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--out", type=Path, default=ROOT / "datasets")
    args = parser.parse_args()

    from app.scientist.experiment_design import Observer, build_pool
    from app.scientist.experiment_design import test_sets as hold_out_sets

    problem = PROBLEMS[args.problem]
    names, target = problem.names, problem.target.name
    pool = build_pool(args.problem, args.seed, 120)
    observer = Observer(args.problem, args.seed, args.noise, pool)
    order = np.random.default_rng([args.seed, 55]).permutation(len(pool))[: args.experiments]

    folder = args.out / f"{args.problem}_seed{args.seed}_noise{args.noise:g}"
    folder.mkdir(parents=True, exist_ok=True)
    ids, xs, ys = [], [], []
    for index in order:
        x, y = observer.run(pool[index], args.samples)
        ids.append(np.full(y.size, index))
        xs.append(x)
        ys.append(y)
    x = np.concatenate(xs)
    write(folder / "observations.csv", ["experiment", *names, target], [np.concatenate(ids), *x.T, np.concatenate(ys)])
    for split, (inputs, truth) in hold_out_sets(args.problem, args.seed).items():
        write(folder / f"hold_out_{split}.csv", [*names, target], [*inputs.T, truth])
    print(f"wrote {folder}")


if __name__ == "__main__":
    main()

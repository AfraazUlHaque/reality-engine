"""Reproduce the benchmark behind the "Discovery results" tab.

    python scripts/run_benchmark.py                 # every study, one run at a time
    python scripts/run_benchmark.py --workers 2     # two runs in parallel (needs free memory)
    python scripts/run_benchmark.py --report-only   # rebuild the study files from the cache

Every finished run is appended to ``research/results/runs.jsonl``, so an interrupted
benchmark carries on where it stopped.  A run is repeated only if its settings or the
simulation and discovery code have changed.  The study files the application reads
are rebuilt after every run.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from collections.abc import Iterable
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.evaluation.aggregate import paired_comparisons, run_record, summarise  # noqa: E402
from app.scientist.config import RunConfig  # noqa: E402

PROBLEMS = ("metabolism", "resource_field", "locomotion", "gray_scott")
METHODS = ("sindy", "symbolic", "neural", "hybrid")
NOISE = 0.05
# The Gray-Scott terms nearly cancel; above about 1% noise not even the true equation can be recovered.
PROBLEM_NOISE = {"gray_scott": 0.01}


def config(problem: str, **settings: Any) -> RunConfig:
    settings.setdefault("noise", PROBLEM_NOISE.get(problem, NOISE))
    return RunConfig(problem=problem, **settings)


def studies(seeds: range, rounds: int, samples: int) -> dict[str, dict[str, Any]]:
    """The designs, most important first."""
    common = {"rounds": rounds, "samples": samples}
    budget = f"{rounds} experiments of {samples} observations, seeds {seeds.start} to {seeds.stop - 1}"
    return {
        "active_selection": {
            "order": 1,
            "description": (
                "Does choosing experiments by the ensemble's uncertainty beat choosing them at random? "
                f"Neural-symbolic hybrid, {budget}. Passive only watches an undisturbed universe."
            ),
            "runs": [
                config(p, method="hybrid", strategy=s, seed=k, **common)
                for k, p, s in product(seeds, PROBLEMS, ("random", "active", "passive"))
            ],
        },
        "method_baselines": {
            "order": 2,
            "description": f"The four discovery methods under random and active selection, {budget}.",
            "runs": [
                config(p, method=m, strategy=s, seed=k, **common)
                for k, p, m, s in product(seeds, PROBLEMS, METHODS, ("random", "active"))
            ],
        },
        "noise_sweep": {
            "order": 3,
            "description": f"The hybrid under 0%, 5% and 10% measurement noise, {budget}.",
            "runs": [
                config(p, method="hybrid", strategy=s, seed=k, noise=noise, **common)
                for k, p, noise, s in product(
                    seeds, ("metabolism", "resource_field"), (0.05, 0.0, 0.1), ("random", "active")
                )
            ],
        },
        "ablation": {
            "order": 4,
            "description": f"The hybrid with one component removed, random selection, {budget}.",
            "runs": [
                config(p, method="hybrid", strategy="random", seed=k, **common, **switches)
                for k, p, switches in product(
                    seeds,
                    ("metabolism", "resource_field"),
                    ({}, {"neural": False}, {"motifs": False}, {"genetic": False}),
                )
            ],
        },
    }


def ablation_of(run: RunConfig) -> str:
    off = [name for name in ("neural", "motifs", "genetic") if not getattr(run, name)]
    return "without " + ", ".join(off) if off else "none"


def run_key(run: RunConfig) -> str:
    return hashlib.sha256(json.dumps(asdict(run), sort_keys=True).encode()).hexdigest()[:16]


def code_version() -> str:
    """Fingerprint of the code and cell-rule weights that can change a result."""
    digest = hashlib.sha256()
    app = ROOT / "backend" / "app"
    for folder in ("scientist", "evaluation", "simulation", "environments", "organisms", "resources"):
        for path in sorted(p for p in (app / folder).rglob("*") if p.suffix in (".py", ".npz")):
            content = path.read_bytes()
            digest.update(path.relative_to(app).as_posix().encode())
            digest.update(content.replace(b"\r\n", b"\n") if path.suffix == ".py" else content)
    return digest.hexdigest()[:12]


def execute(run: RunConfig) -> dict[str, Any]:
    """One discovery run (called in a worker process)."""
    from app.scientist.pipeline import DiscoveryRun

    started = time.perf_counter()
    result = DiscoveryRun(run).execute(detailed=False)
    record = run_record(run, result, ablation_of(run))
    record["wall_seconds"] = time.perf_counter() - started
    if run.method == "hybrid" and run.strategy == "random" and ablation_of(run) == "none":
        record["reference"] = reference_error(run)  # cheap here: this worker just built the same pool
    return record


def reference_error(run: RunConfig) -> float:
    """The true equation's structure fitted to the observations of a random-selection run.

    It shows what the data allow: if even this misses, the failure is not the search's.
    Only the constants are fitted, from several starting points, on training data alone.
    """
    from app.evaluation import metrics
    from app.scientist.experiment_design import Observer, build_pool, test_sets
    from app.scientist.expressions import Factor, SparseModel, Term
    from app.scientist.symbolic_discovery.motifs import EXPONENT_GRID, SATURATION_GRID, refine

    def v(index: int) -> Factor:
        return Factor("var", index)

    pool = build_pool(run.problem, run.seed, run.pool_size, run.laws)
    observer = Observer(run.problem, run.seed, run.noise, pool)
    order = np.random.default_rng([run.seed, 55]).permutation(len(pool))[: run.rounds]
    data = [observer.run(pool[i], run.samples) for i in order]
    x = np.concatenate([d[0] for d in data])
    y = np.concatenate([d[1] for d in data])

    def structures() -> Iterable[list[Term]]:
        if run.problem == "metabolism":
            spread, centre = float(x[:, 2].std()), float(x[:, 2].mean())
            for g in EXPONENT_GRID:
                exponential = Factor("exp", 2, g / spread, centre)
                yield [Term((v(0),)), Term((v(1), exponential)), Term((v(3), v(3)))]
        elif run.problem == "resource_field":
            for g in SATURATION_GRID:
                saturation = Factor("sat", 0, g * float(np.abs(x[:, 0]).mean()))
                yield [Term((v(1),)), Term((v(0),)), Term((v(0), v(0))), Term(), Term((v(2), saturation))]
        elif run.problem == "locomotion":
            yield [Term((v(0),)), Term((v(1), v(3))), Term((v(2), v(4)))]
        else:
            yield [Term((v(2),)), Term((v(0), v(1), v(1))), Term(), Term((v(0),))]

    fits = [refine(SparseModel(t, np.zeros(len(t))), x, y) for t in structures()]
    best = min(fits, key=lambda m: metrics.rmse(m.predict(x), y))
    x_ood, y_ood = test_sets(run.problem, run.seed, run.laws)["ood"]
    return metrics.rmse(best.predict(x_ood), y_ood) / max(float(np.std(y_ood)), 1e-12)


def load_cache(path: Path) -> dict[str, dict[str, Any]]:
    """Latest record for every run key; a line cut off by an interruption is ignored."""
    records: dict[str, dict[str, Any]] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                record = json.loads(line)
                records[record["key"]] = record
            except (ValueError, KeyError):
                continue
    return records


def write_json(path: Path, payload: Any) -> None:
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(payload, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    temporary.replace(path)


def pooled_comparison(records: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Active against random over the three artificial-life laws together (a secondary analysis)."""
    together = [
        {**r, "problem": "artificial life", "seed": f"{r['problem']} {r['seed']}"}
        for r in records
        if r["problem"] != "gray_scott" and r["strategy"] in ("random", "active")
    ]
    found = paired_comparisons(together)
    return found[0] if found else None


def write_study(out: Path, name: str, design: dict[str, Any], cache: dict[str, dict[str, Any]]) -> None:
    records = [cache[run_key(r)] for r in design["runs"] if run_key(r) in cache]
    if not records:
        return
    notes = [design["description"]]
    if len(records) < len(design["runs"]):
        notes.append(f"Incomplete: {len(records)} of {len(design['runs'])} runs have finished.")
    pooled = pooled_comparison(records) if name == "active_selection" else None
    if pooled:
        test = "" if pooled["p_final"] is None else f" (signed-rank p = {pooled['p_final']:.3f})"
        notes.append(
            "Pooled over the three artificial-life laws, a secondary analysis, active selection ended with the lower "
            f"error in {pooled['active_wins_final']} of {pooled['pairs']} seed pairs{test}."
        )
    table: dict[tuple[str, float], list[float]] = {}
    for record in records:
        if "reference" in record:
            table.setdefault((record["problem"], record["noise"]), []).append(record["reference"])
    if table:
        notes.append(
            "For reference, the true equation fitted to the same random observations has a median NRMSE of "
            + ", ".join(
                f"{np.median(values):.3f} ({problem.replace('_', ' ')}, {noise:.0%} noise)"
                for (problem, noise), values in table.items()
            )
            + "."
        )
    write_json(
        out / f"{name}.json",
        {
            "order": design["order"],
            "description": " ".join(notes),
            "generated": datetime.now(UTC).isoformat(timespec="seconds"),
            "planned_runs": len(design["runs"]),
            "finished_runs": len(records),
            "code": sorted({r["code"] for r in records}),
            "environment": {
                "python": platform.python_version(),
                "processor": platform.processor(),
                **{p: version(p) for p in ("numpy", "scipy", "torch", "pysindy", "sympy")},
            },
            "true_equation_reference": [
                {"problem": p, "noise": n, "ood_nrmse": values} for (p, n), values in table.items()
            ],
            "pooled": pooled,
            **summarise(records),
        },
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--studies", default="", help="comma-separated subset, in the order to run them")
    parser.add_argument("--seeds", type=int, default=6, help="seeds per configuration (6 is the fewest for a p-value)")
    # Settings of the methods were chosen while looking at seeds 0-5, so results are reported on fresh ones.
    parser.add_argument("--first-seed", type=int, default=10)
    parser.add_argument("--rounds", type=int, default=10)
    parser.add_argument("--samples", type=int, default=24)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--out", type=Path, default=ROOT / "research" / "results")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    designs = studies(range(args.first_seed, args.first_seed + args.seeds), args.rounds, args.samples)
    chosen = [s for s in args.studies.split(",") if s] or list(designs)
    unknown = sorted(set(chosen) - set(designs))
    if unknown:
        parser.error(f"unknown study: {', '.join(unknown)} (choose from {', '.join(designs)})")

    args.out.mkdir(parents=True, exist_ok=True)
    cache_path = args.out / "runs.jsonl"
    cache = load_cache(cache_path)
    code = code_version()

    todo: dict[str, RunConfig] = {}
    if not args.report_only:
        for name in chosen:
            for run in designs[name]["runs"]:
                key = run_key(run)
                if cache.get(key, {}).get("code") != code:
                    todo.setdefault(key, run)

    print(f"code {code}: {len(todo)} runs to do", flush=True)
    for name in chosen:
        write_study(args.out, name, designs[name], cache)

    started = time.perf_counter()
    with ProcessPoolExecutor(max_workers=args.workers) as pool, cache_path.open("a", encoding="utf-8") as sink:
        futures = {pool.submit(execute, run): (key, run) for key, run in todo.items()}
        for done, future in enumerate(as_completed(futures), start=1):
            key, run = futures[future]
            try:
                record = future.result()
            except Exception as error:  # keep the other runs: a failure is reported, not hidden
                print(f"FAILED {asdict(run)}: {type(error).__name__}: {error}", flush=True)
                continue
            record.update(key=key, code=code)
            cache[key] = record
            sink.write(json.dumps(record, separators=(",", ":")) + "\n")
            sink.flush()
            for name in chosen:
                if any(run_key(r) == key for r in designs[name]["runs"]):
                    write_study(args.out, name, designs[name], cache)
            elapsed = time.perf_counter() - started
            remaining = elapsed / done * (len(todo) - done)
            print(
                f"[{done}/{len(todo)}] {run.problem} {run.method} {run.strategy} seed {run.seed} "
                f"noise {run.noise} {ablation_of(run)}: NRMSE {record['final']['ood_nrmse']:.3f} "
                f"in {record['wall_seconds']:.0f}s, about {remaining / 60:.0f} min left",
                flush=True,
            )
    print("done", flush=True)


if __name__ == "__main__":
    main()

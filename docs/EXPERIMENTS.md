# Running experiments

Three ways, from interactive to reproducible.

## 1. In the interface

- **AI Scientist** runs one discovery: choose the rule, method, selection strategy, number of experiments, noise
  and seed, and watch hypotheses being formed, tested and refuted. Tick *Study the rules of the universe I am
  watching* to use a live universe's coefficients.
- **Experiments** (the builder) repeats runs over methods, strategies and seeds and compares them. Six seeds or more
  are needed before it reports a p-value.
- **Multiverse → Trials** runs variants of a universe from the same seeds and compares what evolves.
- **Observatory** plots a live universe, your saved runs and the committed benchmark.

Every result can be downloaded as a report (Markdown, PDF, CSV, JSON).

## 2. From configuration files

[`configs/`](../configs/) holds ready-made experiments; [its README](../configs/README.md) shows how to submit one.
A configuration plus the code version determines the result (see *Determinism* in
[SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)).

## 3. The benchmark

```powershell
.\.venv\Scripts\python.exe scripts\run_benchmark.py
```

Four studies, described in [experimental_protocol.md](../research/experimental_protocol.md): about 300 discovery
runs, several hours on a laptop CPU. Each finished run is cached in `research/results/runs.jsonl` with a fingerprint
of the code, so an interrupted benchmark continues where it stopped and results made by older code are redone.

Useful options: `--studies active_selection` (a subset), `--seeds`, `--first-seed`, `--rounds`, `--samples`,
`--workers`, `--report-only`.

### Reading a study file

`research/results/<study>.json` contains:

| key | content |
|---|---|
| `description`, `generated`, `planned_runs`, `finished_runs` | what it is and whether it is complete |
| `code`, `environment` | code fingerprint and library versions |
| `summary` | per configuration: mean, median and quartiles of each metric, share of seeds that recovered the law |
| `curves` | the same by number of observations |
| `comparisons` | active against random, paired by seed |
| `true_equation_reference` | error of the true equation's structure fitted to the same random observations: the level that data of this amount and noise permits |

Metric definitions and their limits: [metrics.md](../research/metrics.md).

## Exporting data

```powershell
.\.venv\Scripts\python.exe scripts\export_dataset.py resource_field --seed 3 --noise 0.05
```

See [`datasets/README.md`](../datasets/README.md). A live universe's history can be downloaded from the Universe
screen or `GET /api/universes/{id}/export`.

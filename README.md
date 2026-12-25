# REALITY ENGINE

**An artificial universe where intelligence discovers the laws of life.**

**[▶ Open the live demo](https://reality-engine-qxt1.onrender.com)**. It runs on free hosting: it sleeps when unused, so the first
visit can take about a minute, and it is much slower than on your own computer: an investigation takes several
minutes.

[![CI](https://github.com/AfraazUlHaque/reality-engine/actions/workflows/ci.yml/badge.svg)](https://github.com/AfraazUlHaque/reality-engine/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)
![Runs on CPU](https://img.shields.io/badge/hardware-CPU%20only-lightgrey.svg)

Digital organisms grow from single cells by a neural cellular automaton, forage, move, bite, reproduce, mutate,
regrow their wounds and die. The world they live in obeys three equations that are written in the code and hidden
from the **AI Scientist**, which has to find them again by running experiments, proposing formulas, testing them and
choosing the next experiment according to what it is least sure about. Everything runs on a laptop CPU.

> **Research question.** Can an uncertainty-aware neural-symbolic scientist discover the underlying rules of
> emergent artificial life, predict its behaviour, and generalise its discoveries to previously unseen
> environmental conditions?

The laws are inventions for a simulated world. Recovering them says something about the methods, **nothing about
biology or physics**. The application uses no language model, paid service or GPU.

![Landing page](docs/screenshots/landing.png)

## Contents

- [What you can do with it](#what-you-can-do-with-it)
- [How it works](#how-it-works)
- [Results](#results)
- [Screenshots](#screenshots)
- [Quick start](#quick-start)
- [Deploy your own copy](#deploy-your-own-copy)
- [Configuration](#configuration)
- [Project structure](#project-structure)
- [Testing](#testing)
- [Limitations and future work](#limitations-and-future-work)

## What you can do with it

| Screen | What it does |
|---|---|
| **Universe** | A live world. Play, pause, step and change speed; pan and zoom; press `3` for a 3D view with resources as terrain. Click an organism for its genome, ancestry, energy budget and cells. Use meteors, blooms, droughts, heat waves, plagues, rock walls, wounds and seeding. Export JSON or CSV. |
| **Laboratory** | A specimen dish that runs the trained cell rule in your browser (cut a body, add noise, rotate its neighbourhood, blend body plans) and an editor for the world's rules. |
| **Scientist** | Watch equations being proposed, tested and refuted. Four methods, three ways of choosing experiments, coefficient intervals, calibration and rollout checks, and the true rule on request. |
| **Multiverse** | Run variants of one universe in step, or repeat them over several seeds without a display, including a regeneration test. |
| **Experiments** | Saved, seeded comparisons of methods and selection strategies, with paired statistics. |
| **Observatory** | Population, species, morphology and behaviour diversity, survival curves, mutations, lineage tree and the benchmark results, all measured from simulation records. |

Reports can be downloaded as Markdown, PDF, CSV or JSON. They contain only recorded measurements.

## How it works

```mermaid
flowchart LR
  subgraph Browser
    UI[React interface]
    Dish[Cell rule in TypeScript]
  end
  subgraph Server["FastAPI server"]
    Sim[Universe simulator<br/>NumPy]
    Queue[Job queue]
    Sci[AI Scientist<br/>PySINDy · genetic programming · PyTorch]
    Eval[Scoring against hidden laws]
    Store[(JSON records)]
  end
  UI <-->|REST| Sim
  Sim -->|binary WebSocket frames| UI
  UI --> Queue --> Sci
  Sci -->|sets up experiments| Sim
  Sci --> Eval --> Store
```

The scientific core does not depend on the web layer; a test enforces that.

### 1. Bodies that grow

Each body is a 20 × 20 patch of cells with 12 numbers per cell (colour, opacity and 8 hidden values). Every cell
looks only at its neighbours, adds the organism's six shape genes and passes them through a small neural network
that says how to change. One network, trained for this project (7,000 iterations, about 3.8 CPU hours), grows six
body plans from a single seed cell: *aster, halo, crescent, quadra, diatom* and *trilobe*. It follows the approach of
[Mordvintsev et al., *Growing Neural Cellular Automata*](https://distill.pub/2020/growing-ca/).

The same rule is implemented three times (NumPy for the simulator, PyTorch for training, TypeScript for the browser)
and tests keep them in agreement.

### 2. A world with rules

Organisms feed on a diffusing resource field, spend energy according to temperature and speed, steer towards food
and away from crowds, bite smaller organisms, reproduce with mutation and age. Species are clusters of similar
genomes. Six presets (*Genesis, Abundance, Scarcity, Mutagenic, Scorched, Twisted cells*) change the conditions, and
the same settings with the same seed give the same history.

### 3. Hidden laws

| Law (per tick) | Equation |
|---|---|
| Resource ecology | `ΔR = D∇²R + ρR(1 − R/K) + σ − κBR/(h + R)` |
| Metabolism | `ΔE = εF − βM·exp(a(T − 1)) − γs²` |
| Locomotion | `Δv = −λv + χg ∂R − μc ∂B + noise` |
| Gray–Scott (positive control) | `Δu = D∇²u − uv² + F(1 − u)` |

### 4. A scientist that has to find them

1. It sets up a small experimental world and takes a limited number of noisy observations.
2. It fits candidate formulas with one of four methods: **SINDy** (sparse regression), **symbolic regression**
   (genetic programming), a **neural ensemble**, or a **neural-symbolic hybrid** that adds a search over saturating
   and exponential terms.
3. It ranks hypotheses by BIC, preferring the simpler of two the data cannot separate, and estimates uncertainty
   from bootstrap ensembles.
4. It picks the next experiment **passively** (watching), at **random**, or **actively** (where its hypotheses
   disagree most).
5. It is scored against the noiseless truth on conditions outside the usual ranges. A law counts as *recovered* when
   the normalised error is below 0.05.

The fitting code receives only observations. The true laws are used for scoring, in a separate code path.
Full method: [docs/SCIENTIFIC_METHOD.md](docs/SCIENTIFIC_METHOD.md).

## Results

From the benchmark in [`research/results/`](research/results/): 300 runs on seeds 10–15, which were not used during
development, each with 10 experiments of 24 observations. Error is the normalised RMSE (NRMSE) under conditions
outside the usual ranges; lower is better. Noise is 5 % (1 % for Gray–Scott). The Observatory shows the same files
under *Discovery results*.

**Does choosing experiments by uncertainty beat choosing at random?** Hybrid method, median NRMSE, with the number
of seeds (of 6) that recovered the law:

| Hidden law | Random | Active | Passive (watch only) |
|---|---|---|---|
| Metabolism | 0.053 (3) | 0.051 (3) | 0.151 (1) |
| Resource field | 0.190 (1) | 0.049 (3) | 0.168 (3) |
| Locomotion | 0.043 (4) | 0.039 (4) | 0.062 (3) |
| Gray–Scott (positive control) | 0.085 (1) | 0.032 (5) | 0.426 (0) |

**The answer is "often, but not shown in general".** Active selection ended with the lower error in all 6 seed pairs
for the resource field and Gray–Scott (p = 0.031 each), 4 of 6 for metabolism and 3 of 6 for locomotion, which is no
support there. Over the whole learning curve it was ahead in 4 or 5 of 6 pairs on every law, but with p between 0.06
and 0.16. With six seeds, none of these survives a correction for multiple comparisons. A secondary analysis pooling
the three artificial-life laws (added while the benchmark was running) gives 13 of 18 pairs on final error
(signed-rank p = 0.15) and 14 of 18 over the learning curve (p = 0.002), which suggests active selection reaches a
good law sooner.

**Which method works best?** The three artificial-life laws pooled, 18 runs per cell:

| Method | Random: median NRMSE, recovered | Active: median NRMSE, recovered |
|---|---|---|
| SINDy | 0.393, 2 | 0.241, 4 |
| Symbolic regression (genetic programming) | 0.103, 7 | 0.058, 7 |
| Neural ensemble | 0.669, 0 | 0.530, 0 |
| Neural-symbolic hybrid | 0.069, 8 | 0.039, 10 |

- The hybrid is only modestly ahead of plain symbolic regression, takes about five times as long, and on
  Gray–Scott symbolic regression did better (recovered 5 of 6 random, 6 of 6 active; hybrid 1 and 5).
- **The hybrid's edge comes from its library of saturating and exponential terms**, which are the kinds of term the
  hidden laws use. Without it, recovery fell from 4 of 12 runs to 0. Removing the neural ensemble or the genetic
  search made little or no difference (metabolism and resource field, random selection).
- **The neural ensemble never met the recovery threshold** on shifted conditions.
- **Noise decides most of it.** Hybrid, metabolism and resource field: all 12 runs recovered the law with no noise;
  at 5 % noise 4 (random) and 6 (active); at 10 % noise 1 and 2.
- **Much of the failure is the search's, not the data's.** Fitting the true equation's structure to the same random
  observations gives a median NRMSE of 0.023–0.043, under the 0.05 threshold.
- **Uncertainty is not well calibrated everywhere.** On locomotion the predictive intervals are far too wide.

To reproduce (several hours on a laptop):

```powershell
.\.venv\Scripts\python.exe scripts\run_benchmark.py
```

Protocol: [docs/EXPERIMENTS.md](docs/EXPERIMENTS.md) and
[research/experimental_protocol.md](research/experimental_protocol.md).

## Screenshots

Taken from the running application by the browser tests.

| | |
|---|---|
| **Universe Explorer and inspector**<br>![Universe Explorer](docs/screenshots/universe.png) | **3D view of the same data**<br>![3D view](docs/screenshots/universe-3d.png) |
| **Specimen dish: healing after a cut**<br>![Laboratory](docs/screenshots/laboratory.png) | **AI Scientist at work**<br>![AI Scientist](docs/screenshots/scientist.png) |
| **Two universes under different rules**<br>![Multiverse](docs/screenshots/multiverse.png) | **Observatory**<br>![Observatory](docs/screenshots/observatory.png) |

![Benchmark table comparing random, active and passive experiment selection](docs/screenshots/discovery.png)

## Quick start

Requirements: **Python 3.11** and **Node 24**. No GPU or API key.

### Windows

```powershell
git clone https://github.com/AfraazUlHaque/reality-engine.git
```

```powershell
cd reality-engine
```

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1
```

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\run.ps1
```

Open <http://localhost:8000>.

### Linux

Continuous integration builds and tests on Ubuntu. macOS has not been tried.

```bash
python3.11 -m venv .venv && . .venv/bin/activate
pip install torch==2.14.0 --index-url https://download.pytorch.org/whl/cpu
pip install -r backend/requirements.txt
(cd frontend && npm ci && npm run build)
uvicorn app.main:create_app --factory --app-dir backend --port 8000
```

### Docker

```bash
docker build -t reality-engine .
docker run -p 8000:8000 reality-engine
```

The container starts with the public-demo limits below; add `-e RE_PUBLIC_DEMO=0` for private use. It has no
accounts, so do not expose an unrestricted copy to a network you do not trust.

Troubleshooting and development notes: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Deploy your own copy

[![Deploy to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/AfraazUlHaque/reality-engine)

[`render.yaml`](render.yaml) builds the Docker image on Render's free plan and redeploys after the checks on `main`
pass. A free instance has little processor time and sleeps when unused, so the first visit takes about a minute and
investigations run much more slowly than on a laptop.

**Public-demo mode** (`RE_PUBLIC_DEMO=1`). Everyone who opens a public server shares it, so this mode:

- refuses to delete or save shared records;
- allows one investigation running and one waiting;
- limits the size of investigations, comparisons and trials;
- keeps the newest 25 records of each kind;
- reuses the longest-untouched universe that nobody is watching when all slots are taken;
- computes only the universes someone is watching, and slows them while an investigation runs.

Records on a free host are lost when it restarts.

## Configuration

All settings are optional environment variables ([`.env.example`](.env.example)).

| Variable | Default | Meaning |
|---|---|---|
| `RE_HOST` | `127.0.0.1` | Address to listen on |
| `RE_PORT` | `8000` | Port (`run.ps1`; the container uses `PORT`) |
| `RE_DATA_DIR` | `data` | Where runs, experiments and trials are saved |
| `RE_RESULTS_DIR` | `research/results` | Benchmark files shown in the Observatory |
| `RE_MAX_UNIVERSES` | `12` | Universes alive at once |
| `RE_LOG_LEVEL` | `INFO` | `DEBUG`, `INFO`, `WARNING` or `ERROR` |
| `RE_PUBLIC_DEMO` | off | `1` turns on the limits above |

The API is described in [docs/API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md); a running server also serves an
interactive page at `/docs`.

## Project structure

```text
backend/app/
  simulation/     the universe and its hidden laws
  environments/   neural cellular automaton, reaction-diffusion chamber
  organisms/      genomes and the population
  evolution/      lineage, species, history
  scientist/      learners, experiment selection, the discovery loop
  evaluation/     scoring and statistics
  experiments/    batch comparisons and multiverse trials
  api/ core/      web routes, sessions, jobs, settings
  reports/ storage/
backend/tests/    Python tests
frontend/src/     React interface
frontend/e2e/     browser tests
research/         protocol, metrics, literature notes, benchmark results
scripts/          setup, run, benchmark, training, smoke test
```

**Stack:** Python 3.11, NumPy, SciPy, PyTorch (CPU), PySINDy, SymPy, FastAPI, Pydantic · React 19, TypeScript
(strict), Vite, Tailwind CSS, Zustand, Three.js with React Three Fiber, KaTeX, hand-built SVG charts · pytest,
Vitest, Playwright, Ruff, ESLint, Docker, GitHub Actions.

## Testing

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1 -Dev
```

```powershell
.\.venv\Scripts\python.exe -m pytest
```

In `frontend/`:

```powershell
npm run typecheck
```

```powershell
npm run lint
```

```powershell
npm run test
```

```powershell
npm run e2e
```

The browser tests use the Microsoft Edge that comes with Windows. On every push, GitHub Actions runs the Python and
frontend checks on Linux, builds the container, starts it with 512 MB of memory and runs
[`scripts/smoke_test.py`](scripts/smoke_test.py), which carries out a real investigation.

## Limitations and future work

- One simulator with laws written for it: no claim of generality.
- The laws are low-dimensional and the Scientist is told which quantities to measure.
- The hybrid's saturating and exponential terms suit laws of this kind.
- Six seeds per configuration is a pilot, not a powered study.
- Regrowth is not guaranteed. In 240 runs that cut away one side of a body, 98 % were back to 90 % of their mass
  within 300 steps; every miss was the star-shaped plan (`scripts/measure_regrowth.py`).
- Not built: particle-dynamics and wave or fluid environments, and PySR integration (needs Julia).

Next: more seeds and laws with hidden variables, experiment design that optimises settings instead of choosing from a
pool, PySR as a fifth method, and more environments.

## Documentation

[Scientific method](docs/SCIENTIFIC_METHOD.md) · [Architecture](docs/SYSTEM_ARCHITECTURE.md) ·
[API](docs/API_DOCUMENTATION.md) · [Development](docs/DEVELOPMENT.md) · [Experiments](docs/EXPERIMENTS.md) ·
[Research files](research/) · [Build status](BUILD_STATUS.md) · [Contributing](CONTRIBUTING.md)

## License

[MIT](LICENSE).

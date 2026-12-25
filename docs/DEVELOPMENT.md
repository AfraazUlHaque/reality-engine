# Development

## Requirements

Windows 11 with Python 3.11 and Node 24 (verified with 3.11.9 and 24.13.1). No GPU, no paid service, no API key.
The project was built on a laptop with about 6 GB of usable RAM.

## Set up and run

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1 -Dev
```

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\run.ps1
```

Then open <http://localhost:8000>. The first command creates `.venv`, installs the pinned packages
(`backend/requirements*.txt`, `frontend/package-lock.json`) and builds the interface.

### Working on the interface

Run the API with `scripts\run.ps1`, then in `frontend\`:

```powershell
npm run dev
```

The development server (port 5173) proxies `/api` and `/ws`. It needs noticeably more memory than serving the
built interface; on a busy 8 GB machine use `npm run build` and port 8000 instead.

## Checks

From the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

```powershell
.\.venv\Scripts\ruff.exe check backend scripts
```

```powershell
.\.venv\Scripts\ruff.exe format --check backend scripts
```

`-m "not slow"` skips the end-to-end discovery runs. In `frontend\`:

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

`npm run e2e` drives the built interface (run `npm run build` first) in the Microsoft Edge that ships with Windows;
set `RE_E2E_CHANNEL` for another installed browser. It starts its own server on port 8123 with a temporary data
folder. With `RE_SCREENSHOTS=1` it also writes the screenshots in `docs/screenshots/`.

## Scripts

| script | purpose |
|---|---|
| `scripts/setup.ps1`, `scripts/run.ps1` | install and serve |
| `scripts/smoke_test.py` | check a running public-demo server end to end |
| `scripts/run_benchmark.py` | the evaluation in [experimental_protocol.md](../research/experimental_protocol.md) |
| `scripts/export_dataset.py` | write the data a run sees, and its hold-outs, as CSV |
| `scripts/train_nca.py` | retrain the cell rule (about 4 CPU-hours here) |
| `scripts/make_nca_fixture.py` | refresh the fixture that keeps the TypeScript cell rule equal to NumPy |

## Configuration

Environment variables are listed in [`.env.example`](../.env.example). The application does not read `.env` files.

## Adding things

- **A new discovery method:** implement `Learner.fit(x, y) -> Fit` in `scientist/learners.py`, register it in
  `make_learner` and `scientist/catalog.py`. It receives observations only.
- **A new problem:** subclass `Problem` in `scientist/problems.py` with `experiment`, `passive`, `truth` and
  `rollout`, and register it in `_BUILDERS`.
- **A new universe parameter:** add it to `UniverseParams` with bounds (and to `STRUCTURAL` if it only matters when
  a world is built); the interface reads the schema from `/api/meta`.

## Notes and known obstacles

- **Smart App Control.** On the development machine Windows blocked the native bundler shipped with Vite 8, so Vite
  is pinned to 7. It also blocked a PyTorch DLL once, on first sight; it loaded consistently afterwards. Do not turn
  security features off to run this project: if a file is blocked, report it.
- **Low memory.** Importing PyTorch and PySINDy takes memory and a few seconds on first use. The setup script limits
  Node's heap; `scripts/run_benchmark.py` runs one job at a time by default (about 900 MB).
- **PySR is not included.** It needs a Julia installation. The built-in genetic programming fills the symbolic
  regression role; PySR would be a fifth learner.
- **pandas** was on the planned stack and turned out not to be needed, so it is not a dependency. scikit-learn is
  used through PySINDy.

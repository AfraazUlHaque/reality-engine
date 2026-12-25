# System architecture

## Overview

```mermaid
flowchart LR
  subgraph Browser["Browser (React + TypeScript)"]
    UI[Pages: Universe, Laboratory, Scientist,<br/>Multiverse, Observatory, Experiments]
    Canvas[Canvas renderer<br/>flat map or 3D view]
    Dish[In-browser cell automaton]
  end
  subgraph Server["Python process (FastAPI)"]
    REST[REST routes]
    WS[WebSocket frames]
    Sessions[Session manager<br/>one simulation thread]
    Jobs[Job queue<br/>one worker thread]
    Store[(JSON files<br/>data/)]
  end
  subgraph Science["Scientific core (no web imports)"]
    Sim[Universe simulator<br/>NumPy]
    Sci[AI Scientist<br/>SINDy, GP, neural ensemble]
    Exp[Batches, trials, reports]
  end
  UI -->|HTTP| REST
  Canvas <-->|binary frames| WS
  REST --> Sessions --> Sim
  WS --> Sessions
  REST --> Jobs --> Exp --> Sci --> Sim
  Jobs --> Store
  Dish -.weights once.-> REST
```

In normal use one process serves both the API and the built interface on `http://localhost:8000`.

## Layers

Dependencies point downwards only; the scientific core can be used from a script with no server
(as `scripts/run_benchmark.py` does).

| package (`backend/app/`) | role |
|---|---|
| `api/` | request validation, HTTP errors, frame encoding |
| `core/` | settings, sessions, job queue, errors, structured logging |
| `reports/`, `storage/` | report rendering (Markdown, PDF, CSV, JSON); JSON files on disk |
| `experiments/` | repeated discovery runs, multiverse trials |
| `scientist/` | problems, experiment pool and selection, the four learners, the discovery loop |
| `evaluation/` | metrics and paired comparisons |
| `simulation/` | the hidden laws, universe parameters and presets, the tick |
| `organisms/`, `environments/`, `resources/`, `evolution/` | genomes and population arrays, cell automaton and Gray–Scott, field operators, lineage and statistics |

The interface (`frontend/src/`) is organised by screen under `features/`, with shared `components/` (including the
SVG charts), `services/` (REST client and frame decoding), `hooks/` and `lib/` (the TypeScript copy of the cell
rule, checked against NumPy output by a unit test).

The universe screen has two views of the same frames. The flat map draws on a 2D canvas; the optional 3D view
(`features/universe/World3D.tsx`, loaded only when asked for) uses the same renderer to paint the ground and body
images, then places them in Three.js: resources become terrain and each organism floats above it.

## One tick

See [SCIENTIFIC_METHOD.md](SCIENTIFIC_METHOD.md) for the equations. Organisms are stored as fixed-capacity
structure-of-arrays so that metabolism, locomotion, footprints and the cell update are vectorised across the whole
population. Bodies update on alternate ticks, half the population each time. Each tick also records the inputs and
outcome of each law (the "transitions"); this is the only thing a discovery experiment reads.

## Concurrency and state

- A single **simulation thread** advances every playing universe at its target rate. Each universe has a lock;
  requests take it briefly. A universe nobody is watching is slowed to 2 ticks per second.
- A single **job worker** runs discovery runs, experiments and trials in submission order. A job can be cancelled.
  Its record is written to `data/` when it ends; quitting the server discards jobs still queued or running.
- Live universes are held in memory only (at most `RE_MAX_UNIVERSES`, default 12) and can be exported.
- A universe can be cloned exactly, including its random state, which is how live multiverses start.
- Heavy libraries (PyTorch, PySINDy) are imported when a job first needs them, so the server starts quickly.

## Determinism

Seeds fix the simulator, the experiment pool, the measurement noise and model initialisation. BLAS and PyTorch are
limited to one thread inside a discovery run. The same configuration on the same machine and library versions gives
the same result (checked by a test); different CPUs or library versions may differ in the last digits.

## Live stream

`/ws/universes/{id}` pushes at most 20 frames per second, only when the universe has changed. A frame is a 4-byte
little-endian header length, a JSON header (statistics, organisms, new events), then raw `uint8` arrays in the
order listed in `header.blobs`: resource field, obstacles, biomass and the organisms' body patches.

## Security

The application is a local tool without accounts.

- It listens on `127.0.0.1` unless `RE_HOST` says otherwise, and on a loopback address it refuses other host names
  (DNS rebinding).
- Requests that change state, and WebSocket connections, from another origin are refused.
- Request bodies are validated with Pydantic and unknown fields are rejected.
- There are no secrets, API keys or calls to external services.

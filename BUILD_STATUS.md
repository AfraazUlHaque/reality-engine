# Build status

Last updated 2026-12-25.

## Completed

| milestone | what works |
|---|---|
| 0 Foundation | monorepo, pinned dependencies, setup and run scripts, structured logging, configuration |
| 1 Artificial universe | resource ecology, metabolism, locomotion, temperature, obstacles; Gray–Scott chamber |
| 2 Emergent life | cell-automaton bodies (trained), growth, regeneration, predation, reproduction, mutation, lineage |
| 3 Interface | landing page, Universe Explorer (flat and 3D views), Laboratory, inspector, event feed, live binary stream; redesigned type, colour and layout |
| 4 AI Scientist | SINDy, symbolic regression, neural ensemble, hybrid; uncertainty; refuted hypotheses |
| 5 Active experiments | passive, random and uncertainty-guided selection; paired comparison |
| 6 Multiverse | synchronised variants and seeded head-less trials with a regeneration assay |
| 7 Observatory | population, traits, survival, lineage, benchmark views; reports in four formats |
| Docs | README, `docs/`, `research/` |

## Benchmark

Finished: 300 runs on seeds 10–15, no failures, in `research/results/`. Summary in the [README](README.md#results).
Active selection was ahead in most seeds on two of the three artificial-life laws, not on locomotion, and the gain is
not statistically established with six seeds.

## Remaining

- More seeds, to settle whether active selection helps.
- Predictive intervals are far too wide on locomotion; the cause has not been investigated.
- Not built: particle-dynamics and wave or fluid environments, PySR integration (needs Julia).
- Literature entries marked ◻ still need to be checked against their sources.

## Tests executed

| check | result |
|---|---|
| `pytest` (backend) | full run passed (62 tests) |
| `ruff check`, `ruff format --check` | clean |
| `tsc`, `eslint`, `vite build` | clean (the build warns that the lazily loaded 3D chunk is large) |
| `vitest` | 3 passed (the cell rule in TypeScript matches NumPy) |
| Playwright end-to-end | 9 passed, run after the interface redesign |

## Known bugs and limits

- Healing is imperfect: in 240 runs that cut one side off a body, 98% were back to 90% of their mass within 300 steps;
  every miss was the star-shaped body plan (`scripts/measure_regrowth.py`).
- Jobs that are queued or running are lost if the server stops.
- A universe nobody is watching advances at 2 ticks per second, by design.
- Scientific limits: [docs/SCIENTIFIC_METHOD.md](docs/SCIENTIFIC_METHOD.md#8-limitations-and-threats-to-validity).

## Run

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\setup.ps1
```

```powershell
powershell -ExecutionPolicy RemoteSigned -File scripts\run.ps1
```

Then open <http://localhost:8000>.

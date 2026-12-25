# Contributing

## Setting up

`scripts\setup.ps1 -Dev`, then the checks in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md). Please run them before
proposing a change: `pytest`, `ruff check`, `ruff format --check`, and in `frontend\` `typecheck`, `lint`, `test`.

## Code

- Python is typed; TypeScript is strict.
- Keep the scientific core free of web imports, and heavy libraries imported where they are used.
- Validate input at the API boundary; do not swallow errors.
- A behaviour change comes with a test.

## Scientific integrity

These matter more than any feature.

- Learners receive observations only. Never pass them ground truth, coefficients or true term lists.
- No hand-picked or hard-coded results. Every number shown comes from a simulation or a recorded run.
- Do not tune a method on the seeds used to report it. Say which seeds were used for development.
- Do not move the recovery threshold to make a result look better.
- Report failed runs and negative results.
- Changing the simulator or the methods invalidates cached benchmark runs; the script detects this, so re-run it
  and commit the new study files together with the change.

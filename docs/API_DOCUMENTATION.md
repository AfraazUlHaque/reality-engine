# API

Base URL `http://localhost:8000`. JSON in and out. The machine-readable schema is at `/openapi.json`, with an
interactive page at `/docs` (that page loads its viewer from a public CDN).

**Errors.** `404` unknown id · `400` a request the engine refuses, with the reason in `detail` · `422` a body that
fails validation (unknown fields are rejected) · `403` cross-origin write · `400` unexpected host name.

## Service

| method and path | purpose |
|---|---|
| `GET /api/health` | status, version, uptime |
| `GET /api/meta` | presets, parameter schema, body plans, genes, interventions |
| `GET /api/cells` | cell-rule weights and body-plan targets for the in-browser dish |

## Universes

| method and path | body or query | purpose |
|---|---|---|
| `GET /api/universes` | | list |
| `POST /api/universes` | `{kind: "life"\|"reaction", preset, overrides, name, pattern, size, seed}` | create (201) |
| `GET /api/universes/{id}` | | state and parameters |
| `DELETE /api/universes/{id}` | | remove (204) |
| `POST /api/universes/{id}/control` | `{action: "play"\|"pause"\|"step"\|"speed", speed, ticks}` | run it |
| `POST /api/universes/{id}/reset` | | rebuild from the starting parameters |
| `PATCH /api/universes/{id}/params` | `{changes: {...}}` | change rules live; world-shape parameters are refused |
| `POST /api/universes/{id}/intervene` | `{kind, x, y, radius, organism_id, archetype}` | meteor, bloom, damage, spawn, wall, erase, drought, heatwave, cull (`perturb` for a reaction chamber) |
| `POST /api/universes/{id}/clone` | `{changes, name}` | exact copy, optionally under other rules (201) |
| `GET /api/universes/{id}/organisms` | | living organisms |
| `GET /api/universes/{id}/organisms/{oid}` | | full record: genome, lineage, mutations, body cells (base64) |
| `GET /api/universes/{id}/events` | `?since=` | event feed after a sequence number |
| `GET /api/universes/{id}/analytics` | `?points=` | time series, species, survival, lineage, traits |
| `GET /api/universes/{id}/export` | `?format=json\|csv` | download |

## Multiverses and trials

| method and path | body | purpose |
|---|---|---|
| `POST /api/multiverse` | `{name, preset, overrides, from_universe, variants: [{label, changes}]}` (2–4) | synchronised universes |
| `GET /api/multiverse`, `GET /api/multiverse/{id}` | | list, describe |
| `POST /api/multiverse/{id}/control` | as for a universe | advance all members together |
| `GET /api/multiverse/{id}/history` | `?points=` | comparable time series |
| `DELETE /api/multiverse/{id}` | | remove |
| `POST /api/multiverse/trials` | `{name, preset, overrides, variants (1–6), seeds (1–8), ticks (100–6000), regeneration_assay}` | head-less comparison (202, job) |
| `GET /api/multiverse/trials`, `GET …/trials/{id}` | | list, read |
| `POST …/trials/{id}/cancel`, `DELETE …/trials/{id}` | | cancel, delete |

## AI Scientist

| method and path | body | purpose |
|---|---|---|
| `GET /api/scientist/catalog` | | problems, variables, methods, strategies |
| `POST /api/scientist/runs` | `{problem, method, strategy, rounds, samples, noise, seed, neural, motifs, genetic, laws, universe_id}` | start a discovery run (202, job) |
| `GET /api/scientist/runs`, `GET …/runs/{id}` | | list, read (with live progress) |
| `POST …/runs/{id}/cancel`, `DELETE …/runs/{id}` | | cancel, delete |

`problem`: `metabolism`, `resource_field`, `locomotion`, `gray_scott`. `method`: `sindy`, `symbolic`, `neural`,
`hybrid`. `strategy`: `passive`, `random`, `active`. `universe_id` studies the coefficients of a live universe.

## Experiments, configurations, results, reports

| method and path | body or query | purpose |
|---|---|---|
| `POST /api/experiments` | `{name, problem, methods, strategies, rounds, samples, noise, seeds, pool_size, neural, motifs, genetic, laws}` (at most 60 runs) | batch of runs (202, job) |
| `GET /api/experiments`, `GET …/{id}`, `POST …/{id}/cancel`, `DELETE …/{id}` | | manage |
| `GET /api/configs`, `POST /api/configs`, `DELETE /api/configs/{id}` | an experiment body | saved settings |
| `GET /api/results` | | benchmark files in `research/results` |
| `GET /api/reports/{kind}/{id}` | `kind`: `run`, `experiment`, `trial`, `universe`; `?format=md\|pdf\|csv\|json` | download a report |

## Jobs

Runs, experiments and trials share one record: `{id, kind, title, config, status, created, finished, error,
progress, result}` with `status` one of `queued`, `running`, `done`, `error`, `cancelled`. One job runs at a time.

## WebSocket

`/ws/universes/{id}`: binary frames (layout in [SYSTEM_ARCHITECTURE.md](SYSTEM_ARCHITECTURE.md)). The client may send
`{"view": "rgba"|"hidden"}` to choose how bodies are coloured, and `{"visible": false}` to stop frames while hidden.
Close codes: 4403 other origin, 4404 unknown universe.

## Example

```powershell
$run = Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/scientist/runs -ContentType 'application/json' -Body '{"problem":"metabolism","rounds":8,"seed":1}'
Invoke-RestMethod "http://localhost:8000/api/scientist/runs/$($run.id)"
```

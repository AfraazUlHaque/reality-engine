# Experimental protocol

The evaluation behind the hypothesis in [research_questions.md](research_questions.md). Run it with:

```powershell
.\.venv\Scripts\python.exe scripts\run_benchmark.py
```

## Fixed settings

| setting | value |
|---|---|
| experiments per run | 10 (the first 2 random, shared by random and active) |
| observations per experiment | 24 |
| experiment pool | 120 per problem and seed |
| measurement noise | 5 % of each quantity's spread (Gray–Scott: 1 %) |
| seeds | 10–15 |
| recovery threshold | normalised error on shifted hold-outs below 0.05 |

A seed fixes the pool, the noise, the opening experiments and the hold-out sets, so strategies and methods are
compared on the same footing.

## Studies

| study | factors | unique runs |
|---|---|---|
| `active_selection` | 4 problems × hybrid × {random, active, passive} × 6 seeds | 72 |
| `method_baselines` | 4 problems × {SINDy, symbolic, neural, hybrid} × {random, active} × 6 seeds | 144 (hybrid runs are shared) |
| `noise_sweep` | {metabolism, resource field} × {0, 5, 10 %} × {random, active} × 6 seeds | 48 (5 % runs are shared) |
| `ablation` | {metabolism, resource field} × hybrid without {neural distillation, motif search, genetic programming} | 36 (full runs are shared) |

## Analysis, fixed in advance

- **Primary** (per problem, hybrid): active against random, paired by seed, on (a) the final error on shifted
  hold-outs and (b) the area under the learning curve of its logarithm; two-sided Wilcoxon signed-rank test.
- **Secondary:** the same comparison pooled over the three artificial-life laws. This one was added while the
  benchmark was running, after a handful of runs and before any study was complete.
- **Descriptive:** share of seeds that recover each law, observations needed to recover it and stay recovered, term
  F1, coefficient error, rollout error, calibration, run time.
- **Reference:** the true equation's structure fitted to the random strategy's observations, to separate "the
  search failed" from "the data do not allow it".

## What would count against the hypothesis

Active selection not ending with lower error in most seeds, or doing so only on the positive control. A tie counts
as no support.

## Power, stated plainly

With six seeds the smallest possible two-sided p is 0.031, reached only when all six pairs agree. With eight primary
tests, none can survive a Bonferroni correction. The study can show a consistent direction and its size; it cannot
establish small effects. More seeds (`--seeds`) are the obvious extension.

## Development versus evaluation

Method choices (exponent bound, one-parameter-per-two-observations rule, library cap, Gray–Scott observation
design and noise level) were made while looking at seeds 0–5. Seeds 10–15 were not used for any of them.

## Deviations

- Gray–Scott runs at 1 % noise: at 5 % even the true equation cannot be recovered.
- The ablation covers two problems, not three, to keep the total run time to some hours on a laptop.

## Environment

Recorded in each study file (`environment`, `code`). No GPU.

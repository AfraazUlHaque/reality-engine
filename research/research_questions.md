# Research questions

## Primary question

> Can an uncertainty-aware neural-symbolic scientist discover the underlying rules of emergent artificial life,
> predict its behaviour, and generalise its discoveries to previously unseen environmental conditions?

## Hypothesis

> Uncertainty-guided active experiment selection improves the recovery and generalisation of hidden
> artificial-life dynamics compared with random experiment selection under limited and noisy observations.

## Sub-questions and how each is tested

| # | Question | Test |
|---|---|---|
| RQ1 | Does active selection end with less error on unseen conditions than random selection, with the same number of observations? | `active_selection` study: paired by seed, Wilcoxon signed-rank test on final error and on the area under the learning curve |
| RQ2 | How do SINDy, symbolic regression, a neural ensemble and the neural-symbolic hybrid compare? | `method_baselines` study |
| RQ3 | How does measurement noise change the answers? | `noise_sweep` study (0 %, 5 %, 10 %) |
| RQ4 | Which parts of the hybrid matter? | `ablation` study: remove the neural distillation, the motif search or the genetic programme |
| RQ5 | Is intervening better than only watching? | the `passive` strategy in `active_selection` |

## What the words mean here

- **Rule / law.** One of the three update equations the simulator applies each tick (resource field, metabolism,
  locomotion), plus the Gray-Scott substrate equation used as a positive control. They are written into the code;
  the scientist never sees their coefficients or form.
- **Discovery.** A model fitted only to noisy observations; the symbolic methods give a closed-form expression.
- **Recovery.** Normalised RMSE below 0.05 on hold-out conditions shifted beyond the usual ranges. This threshold
  was fixed before the benchmark and never tuned.
- **Generalisation.** Error against the noiseless law on those shifted hold-out conditions, which no experiment in
  the pool can set up in full.

## What is not claimed

- Nothing here is a biological law. The organisms are a simulation and their "laws" are choices made by the author
  of the simulator.
- A *learned relationship* (what a model fitted) is distinct from a *simulated rule* (what the program does) and
  from a *physical law* (what nature does). This project can only study the first two.
- The neural cellular automaton that builds bodies is learned, not a law to be rediscovered; it is never a target.

# Baselines

All four methods get the same observations and the same experiment pool and report through one interface
(`backend/app/scientist/learners.py`).

| key | method | what it searches | uncertainty |
|---|---|---|---|
| `sindy` | SINDy baseline | polynomials up to degree 2 (3 for the ecology and Gray-Scott laws), sparsified with PySINDy's STLSQ over six thresholds, chosen by BIC | 24 bootstrap refits |
| `symbolic` | symbolic regression baseline | multi-gene genetic programming (population 120, 30 generations) over `+ − × ÷ exp` | top 4 structures × 8 bootstrap refits |
| `neural` | neural dynamics baseline | ensemble of small MLPs predicting the change per tick | ensemble disagreement |
| `hybrid` | neural-symbolic hybrid | SINDy + motif search (saturating and exponential factors, constants fitted by variable projection) on raw data and on the neural ensemble's denoised predictions + genetic programming on the denoised predictions; all refitted and scored on raw data | top 4 structures × 8 bootstrap refits |

## Fairness

- The hybrid has a richer hypothesis space than the SINDy and symbolic baselines (the saturation and exponential
  motifs are built in). That is its design, but it means "hybrid beats SINDy" partly says "having the right motifs
  helps". The `ablation` study separates this.
- The neural baseline cannot name terms or extrapolate a functional form; its OOD error is expected to be high.
- Ranking rule shared by the symbolic methods: hypotheses with more than one parameter per two observations are
  discarded; among those within a BIC of 6 of the best, the simplest leads.

## Selection strategies

| key | what chooses the next experiment |
|---|---|
| `passive` | nothing: samples from watching an undisturbed universe |
| `random` | a random order over a pool of 120 experiments |
| `active` | after two random opening experiments, the unused pool experiment with the highest mean `½ log(1 + epistemic variance / noise variance)` over its inputs |

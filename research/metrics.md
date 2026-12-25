# Metrics

Implemented in `backend/app/evaluation/metrics.py` and `aggregate.py`. All error metrics use noiseless ground truth
on hold-out inputs, so they measure the discovered law, not the noise.

| metric | definition | notes and limits |
|---|---|---|
| `id_rmse`, `ood_rmse` | root mean squared error of the leading hypothesis on hold-out inputs inside (ID) / outside (OOD) the training ranges | 24 fresh experiments per split, up to 40 points each |
| `ood_nrmse` | `ood_rmse / std(y_ood)` | 1.0 is no better than predicting the mean; the headline number |
| `recovered` | `ood_nrmse < 0.05` | a fixed threshold; binary, so it hides how close a miss was |
| `rollout_rmse` | error after integrating the discovered law for many ticks alongside the simulator (metabolism 60, resource field 50, locomotion 40, Gray-Scott 100 steps) | errors compound; locomotion is compared with movement noise switched off |
| `variable_f1` | which inputs matter: an input matters if shuffling its column changes predictions by more than 5 % of their spread; F1 against the true set | works for any model, including neural |
| `term_precision`, `term_recall`, `term_f1` | structural match of additive terms (`F`, `M*exp(T)`, `B*sat(R)`, …) with the true law's terms; negligible terms (< 1 % of the target's spread) are pruned first | ignores constants inside motifs; not defined for neural models |
| `coefficient_error` | median relative error of the coefficients of the true terms that were found, with exponentials re-centred at T = 1 | only for sparse models; only over matched terms, so read it with `term_f1` |
| `complexity` | number of terms plus fitted nonlinear constants (sparse), tree size (genetic), weights (neural) | not comparable across model families |
| `coverage`, `calibration_error` | share of noisy observations inside the ensemble's nominal 50/80/90/95 % intervals; mean absolute gap | tests the uncertainty used for selection |
| `compute_seconds` | wall-clock time of the whole run | depends on the machine and on what else it is doing |

## Comparing strategies

- **Samples to recovery**: observations used when the leading hypothesis first became recovered *and stayed so* for
  the rest of the run. Runs that never get there are reported as "never", not dropped from the fraction.
- **Paired comparison** (`paired_comparisons`): active and random runs that share problem, method, noise, samples and
  seed are paired. Reported: how often active ends lower, the median of `log10(active / random)`, the same for the
  area under the learning curve (mean of `log10` error over rounds), and two-sided Wilcoxon signed-rank p-values.
  With fewer than six pairs no p-value is shown: the test cannot reach 0.05 below that.
- No correction for multiple comparisons is applied. With several problems, treat a single small p-value with
  caution.

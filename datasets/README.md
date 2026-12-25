# Datasets

No data is committed: every observation comes from the simulator and is reproducible from a problem, a seed
and a noise level. To write the files a discovery run would learn from and be scored on:

```powershell
.\.venv\Scripts\python.exe scripts\export_dataset.py metabolism --seed 0 --noise 0.05
```

That creates `datasets/metabolism_seed0_noise0.05/` with

| file | contents |
|---|---|
| `observations.csv` | noisy measurements of 10 pool experiments in random order, 24 rows each |
| `hold_out_id.csv` | noiseless ground truth under the usual conditions |
| `hold_out_ood.csv` | noiseless ground truth under conditions outside the training range |

Problems: `metabolism`, `resource_field`, `locomotion`, `gray_scott`. Variables and units are listed in
[docs/SCIENTIFIC_METHOD.md](../docs/SCIENTIFIC_METHOD.md). The exported folders are ignored by git.

# Experiment configurations

Each file is an `ExperimentConfig` (see `backend/app/experiments/batch.py`): everything needed to repeat a
comparison exactly, including the seeds.

Run one from PowerShell while the application is running:

```powershell
Invoke-RestMethod -Method Post -Uri http://localhost:8000/api/experiments -ContentType 'application/json' -InFile configs/active_vs_random.json
```

It appears on the Experiments screen. `POST /api/configs` with the same body saves it there for later.

"""The Experiment Builder: saved configurations, batch runs and benchmark results."""

from __future__ import annotations

import json
import logging
import uuid
from typing import Any

from fastapi import APIRouter, Depends, Response

from ..core import demo
from ..experiments.batch import ExperimentConfig, run_batch
from .deps import AppState, state

router = APIRouter(prefix="/api", tags=["experiments"])
log = logging.getLogger(__name__)


@router.post("/experiments", status_code=202)
def start_experiment(config: ExperimentConfig, app: AppState = Depends(state)) -> dict[str, Any]:
    if app.settings.public_demo:
        runs = len(config.methods) * len(config.strategies) * len(config.seeds)
        demo.check_experiment(runs, config.rounds, config.samples, config.pool_size)
        demo.check_queue(job.status for job in list(app.jobs.jobs.values()))
    job = app.jobs.submit(
        "experiment",
        config.name,
        config.model_dump(),
        lambda job: run_batch(config, job.report, job.cancel.is_set),
    )
    return job.record()


@router.get("/experiments")
def list_experiments(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    return app.jobs.list("experiment")


@router.get("/experiments/{jid}")
def get_experiment(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.get("experiment", jid)


@router.post("/experiments/{jid}/cancel")
def cancel_experiment(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.cancel("experiment", jid)


@router.delete("/experiments/{jid}", status_code=204)
def delete_experiment(jid: str, app: AppState = Depends(state)) -> Response:
    app.jobs.delete("experiment", jid)
    return Response(status_code=204)


@router.get("/configs")
def list_configs(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    return [{"id": key, "config": app.store.load("configs", key)} for key in app.store.keys("configs")]


@router.post("/configs", status_code=201)
def save_config(config: ExperimentConfig, app: AppState = Depends(state)) -> dict[str, Any]:
    key = f"config-{uuid.uuid4().hex[:10]}"
    app.store.save("configs", key, config.model_dump())
    return {"id": key, "config": config.model_dump()}


@router.delete("/configs/{key}", status_code=204)
def delete_config(key: str, app: AppState = Depends(state)) -> Response:
    app.store.delete("configs", key)
    return Response(status_code=204)


@router.get("/results")
def benchmark_results(app: AppState = Depends(state)) -> dict[str, Any]:
    """Aggregated benchmark files committed under research/results."""
    out: dict[str, Any] = {}
    folder = app.settings.results_dir
    if folder.is_dir():
        for path in sorted(folder.glob("*.json")):
            try:
                out[path.stem] = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                log.warning("unreadable result file", extra={"file": path.name})
    return out

"""The AI Scientist: what it can study, and its discovery runs."""

from __future__ import annotations

from dataclasses import asdict
from typing import Any

from fastapi import APIRouter, Depends, Response

from ..core import demo
from ..core.jobs import Job
from ..scientist.catalog import METHODS, STRATEGIES
from ..scientist.config import RunConfig
from ..scientist.problems import LAW_NAMES, PROBLEMS, law_overrides
from ..simulation.laws import Laws
from ..simulation.params import UniverseParams
from ..simulation.universe import Universe
from .deps import AppState, state
from .schemas import RunRequest

router = APIRouter(prefix="/api/scientist", tags=["scientist"])


@router.get("/catalog")
def catalog() -> dict[str, Any]:
    schema = UniverseParams.model_json_schema()["properties"]
    return {
        "methods": METHODS,
        "strategies": STRATEGIES,
        "laws": [
            {
                "name": name,
                "default": asdict(Laws())[name],
                "min": schema[name]["minimum"],
                "max": schema[name]["maximum"],
            }
            for name in LAW_NAMES
        ],
        "problems": [
            {
                "key": p.key,
                "title": p.title,
                "summary": p.summary,
                "variables": [asdict(v) for v in p.variables],
                "target": asdict(p.target),
                "factors": [{"name": k, **asdict(f)} for k, f in p.factors.items()],
                "truth_latex": p.truth_latex,  # the interface keeps this hidden until asked
                "truth_terms": p.truth_terms,
            }
            for p in PROBLEMS.values()
        ],
    }


@router.post("/runs", status_code=202)
def start_run(body: RunRequest, app: AppState = Depends(state)) -> dict[str, Any]:
    if app.settings.public_demo:
        demo.check_run(body.rounds, body.samples)
        demo.check_queue(job.status for job in list(app.jobs.jobs.values()))
    laws = dict(body.laws)
    source = None
    if body.universe_id:
        session = app.manager.get(body.universe_id)
        with session.lock:
            if not isinstance(session.world, Universe):
                raise ValueError("only life universes have laws to study")
            params = session.world.params
        laws = {name: getattr(params, name) for name in LAW_NAMES} | laws
        source = {"id": session.sid, "name": session.name}

    config = RunConfig(
        **body.model_dump(exclude={"laws", "universe_id"}),
        laws=law_overrides(laws),
    )
    config.validate()  # reject a bad request before anything is queued

    def work(job: Job) -> dict[str, Any]:
        from ..scientist.pipeline import DiscoveryRun  # the numerical back ends load here, off the request path

        return DiscoveryRun(config).execute(job.report, job.cancel.is_set)

    title = f"{PROBLEMS[config.problem].title.split(':')[0]}: {config.method}, {config.strategy}"
    job = app.jobs.submit("run", title, {**asdict(config), "laws": dict(config.laws), "universe": source}, work)
    return job.record()


@router.get("/runs")
def list_runs(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    return app.jobs.list("run")


@router.get("/runs/{jid}")
def get_run(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.get("run", jid)


@router.post("/runs/{jid}/cancel")
def cancel_run(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.cancel("run", jid)


@router.delete("/runs/{jid}", status_code=204)
def delete_run(jid: str, app: AppState = Depends(state)) -> Response:
    app.jobs.delete("run", jid)
    return Response(status_code=204)

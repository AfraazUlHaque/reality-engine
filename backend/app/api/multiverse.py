"""Multiverses: synchronised variants of one universe, and head-less trials."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from ..core import demo
from ..core.sessions import Session
from ..experiments.trials import TrialConfig, run_trial
from ..simulation.params import preset_params
from ..simulation.universe import Universe
from ..storage import to_jsonable
from .deps import AppState, state
from .schemas import Control, MultiverseCreate
from .universes import detail

router = APIRouter(prefix="/api/multiverse", tags=["multiverse"])


def _describe(app: AppState, gid: str) -> dict[str, Any]:
    members = sorted(app.manager.group(gid), key=lambda s: s.origin["index"])
    return {
        "id": gid,
        "name": members[0].origin["multiverse"],
        "from_universe": members[0].origin.get("cloned_from"),
        "members": [{**detail(m), "variant": m.origin["variant"]} for m in members],
    }


# Trials are declared before "/{gid}" so their paths are not read as a multiverse id.
@router.post("/trials", status_code=202)
def start_trial(config: TrialConfig, app: AppState = Depends(state)) -> dict[str, Any]:
    if app.settings.public_demo:
        demo.check_trial(len(config.variants) * len(config.seeds), config.ticks)
        demo.check_queue(job.status for job in list(app.jobs.jobs.values()))
    job = app.jobs.submit(
        "trial",
        config.name,
        config.model_dump(),
        lambda job: run_trial(config, job.report, job.cancel.is_set),
    )
    return job.record()


@router.get("/trials")
def list_trials(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    return app.jobs.list("trial")


@router.get("/trials/{jid}")
def get_trial(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.get("trial", jid)


@router.post("/trials/{jid}/cancel")
def cancel_trial(jid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return app.jobs.cancel("trial", jid)


@router.delete("/trials/{jid}", status_code=204)
def delete_trial(jid: str, app: AppState = Depends(state)) -> Response:
    app.jobs.delete("trial", jid)
    return Response(status_code=204)


@router.get("")
def list_multiverses(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    groups = sorted({s.group for s in app.manager.sessions.values() if s.group})
    return [_describe(app, gid) for gid in groups]


@router.post("", status_code=201)
def create_multiverse(body: MultiverseCreate, app: AppState = Depends(state)) -> dict[str, Any]:
    if len({v.label for v in body.variants}) != len(body.variants):
        raise ValueError("variant labels must be distinct")
    source = app.manager.get(body.from_universe) if body.from_universe else None
    worlds: list[Universe] = []
    for variant in body.variants:  # build all first, so a bad variant creates nothing
        if source is None:
            worlds.append(Universe(preset_params(body.preset, {**body.overrides, **variant.changes})))
        else:
            with source.lock:
                if not isinstance(source.world, Universe):
                    raise ValueError("only life universes can be split")
                worlds.append(source.world.clone(variant.changes))
    app.manager.ensure_capacity(len(worlds))
    gid = app.manager.new_id()
    for index, (variant, world) in enumerate(zip(body.variants, worlds, strict=True)):
        session = Session(app.manager.new_id(), world, variant.label, preset=body.preset, group=gid)
        session.origin = {
            "kind": "life",
            "params": world.params.model_dump(),
            "multiverse": body.name,
            "variant": variant.model_dump(),
            "index": index,
            "cloned_from": body.from_universe,
        }
        app.manager.add(session)
    return _describe(app, gid)


@router.get("/{gid}")
def get_multiverse(gid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return _describe(app, gid)


@router.post("/{gid}/control")
def control(gid: str, body: Control, app: AppState = Depends(state)) -> dict[str, Any]:
    app.manager.control([s.sid for s in app.manager.group(gid)], body.action, body.speed, body.ticks)
    return _describe(app, gid)


@router.get("/{gid}/history")
def history(gid: str, points: int = Query(300, ge=10, le=3000), app: AppState = Depends(state)) -> list[dict[str, Any]]:
    out = []
    for member in sorted(app.manager.group(gid), key=lambda s: s.origin["index"]):
        with member.lock:
            world = member.world
            assert isinstance(world, Universe)
            out.append(
                to_jsonable(
                    {
                        "id": member.sid,
                        "label": member.name,
                        "step": world.step_count,
                        "history": world.history.as_dict(points),
                        "totals": dict(world.totals),
                    }
                )
            )
    return out


@router.delete("/{gid}", status_code=204)
def delete_multiverse(gid: str, app: AppState = Depends(state)) -> Response:
    for member in app.manager.group(gid):
        app.manager.delete(member.sid)
    return Response(status_code=204)

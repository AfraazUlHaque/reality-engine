"""Universes: create, run, perturb, inspect and measure."""

from __future__ import annotations

import base64
import csv
import io
import json
import time
from collections import Counter
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Query, Response

from ..core.errors import NotFoundError
from ..core.sessions import Session
from ..organisms.genome import TRAIT_INDEX, TRAITS
from ..simulation.universe import Universe
from ..storage import to_jsonable
from .deps import AppState, state
from .schemas import CloneRequest, Control, Intervention, ParamsPatch, UniverseCreate

router = APIRouter(prefix="/api/universes", tags=["universes"])


def _life(session: Session) -> Universe:
    if not isinstance(session.world, Universe):
        raise ValueError("this operation needs a life universe")
    return session.world


def detail(session: Session) -> dict[str, Any]:
    with session.lock:
        out = session.describe()
        world = session.world
        if isinstance(world, Universe):
            out["params"] = world.params.model_dump()
            out |= world.summary()
        else:
            out["summary"] = world.summary()
        out["actions"] = session.actions[-50:]
        return to_jsonable(out)


@router.get("")
def list_universes(app: AppState = Depends(state)) -> list[dict[str, Any]]:
    sessions = sorted(app.manager.sessions.values(), key=lambda s: s.created)
    return [s.describe() for s in sessions]


@router.post("", status_code=201)
def create_universe(body: UniverseCreate, app: AppState = Depends(state)) -> dict[str, Any]:
    if body.kind == "reaction":
        session = app.manager.create_reaction(body.pattern, body.size, body.seed, body.name)
    else:
        session = app.manager.create_life(body.preset, body.overrides, body.name)
    return detail(session)


@router.get("/{sid}")
def get_universe(sid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return detail(app.manager.get(sid))


@router.delete("/{sid}", status_code=204)
def delete_universe(sid: str, app: AppState = Depends(state)) -> Response:
    app.manager.delete(sid)
    return Response(status_code=204)


@router.post("/{sid}/control")
def control(sid: str, body: Control, app: AppState = Depends(state)) -> dict[str, Any]:
    session = app.manager.get(sid)
    ids = [s.sid for s in app.manager.group(session.group)] if session.group else [sid]
    app.manager.control(ids, body.action, body.speed, body.ticks)
    return session.describe()


@router.post("/{sid}/reset")
def reset(sid: str, app: AppState = Depends(state)) -> dict[str, Any]:
    return detail(app.manager.reset(sid))


@router.patch("/{sid}/params")
def patch_params(sid: str, body: ParamsPatch, app: AppState = Depends(state)) -> dict[str, Any]:
    session = app.manager.get(sid)
    with session.lock:
        _life(session).set_params(body.changes)
        session.record("params", changes=body.changes)
    return detail(session)


@router.post("/{sid}/intervene")
def intervene(sid: str, body: Intervention, app: AppState = Depends(state)) -> dict[str, Any]:
    session = app.manager.get(sid)
    with session.lock:
        world = session.world
        if isinstance(world, Universe):
            result = world.intervene(body.kind, body.x, body.y, body.radius, body.organism_id, body.archetype)
        elif body.kind == "perturb":
            world.perturb(body.x, body.y, body.radius)
            result = {"kind": "perturb", "affected": 1}
        else:
            raise ValueError("a reaction chamber only supports 'perturb'")
        session.record("intervene", **body.model_dump(exclude_none=True))
    return result


@router.post("/{sid}/clone", status_code=201)
def clone(sid: str, body: CloneRequest, app: AppState = Depends(state)) -> dict[str, Any]:
    source = app.manager.get(sid)
    app.manager.ensure_capacity(1)
    with source.lock:
        world = _life(source).clone(body.changes)
    new_id = app.manager.new_id()
    copy = Session(new_id, world, body.name or f"{source.name} (clone)", preset=source.preset, speed=source.speed)
    copy.origin = {"kind": "life", "params": world.params.model_dump(), "cloned_from": sid, "at": world.step_count}
    app.manager.add(copy)
    return detail(copy)


@router.get("/{sid}/organisms")
def organisms(sid: str, app: AppState = Depends(state)) -> list[dict[str, Any]]:
    session = app.manager.get(sid)
    with session.lock:
        return _life(session).organisms()


def _image(array: np.ndarray | None) -> str | None:
    return None if array is None else base64.b64encode(array.tobytes()).decode("ascii")


@router.get("/{sid}/organisms/{oid}")
def organism(sid: str, oid: int, app: AppState = Depends(state)) -> dict[str, Any]:
    session = app.manager.get(sid)
    with session.lock:
        world = _life(session)
        info = world.inspect(oid)
        if info is None:
            raise NotFoundError(f"organism #{oid} has no record in this universe")
        info["step"] = world.step_count
        info["body"] = _image(world.body_of(oid, "rgba"))
        info["body_hidden"] = _image(world.body_of(oid, "hidden"))
    return to_jsonable(info)


@router.get("/{sid}/events")
def events(sid: str, since: int = 0, app: AppState = Depends(state)) -> list[dict[str, Any]]:
    session = app.manager.get(sid)
    with session.lock:
        return [e for e in _life(session).events if e["seq"] > since]


@router.get("/{sid}/analytics")
def analytics(sid: str, points: int = Query(400, ge=10, le=3000), app: AppState = Depends(state)) -> dict[str, Any]:
    """Everything the Observatory plots, measured from the running universe."""
    session = app.manager.get(sid)
    session.observed_at = time.monotonic()  # someone is studying it, so keep it at its set speed
    with session.lock:
        world = _life(session)
        pop = world.pop
        slots = pop.living
        genome = pop.genome[slots]
        living = {int(i) for i in pop.oid[slots]}
        genes = Counter(m["gene"] for r in world.lineage.records.values() for m in r["mutations"])
        out = {
            "step": world.step_count,
            "history": world.history.as_dict(points),
            "species": world.species.species[-200:],
            "totals": dict(world.totals),
            "survival": world.survival(),
            "lineage": world.lineage.tree(living),
            "mutation_counts": dict(genes.most_common()),
            "traits": {t.name: genome[:, TRAIT_INDEX[t.name]] for t in TRAITS},
            "trait_ranges": {t.name: [t.low, t.high] for t in TRAITS},
            "energy": pop.energy[slots],
            "mass": pop.mass[slots],
            "age": pop.age[slots],
            "generation": pop.generation[slots],
            "offspring": pop.offspring[slots],
        }
        return to_jsonable(out)


@router.get("/{sid}/export")
def export(sid: str, format: str = Query("json", pattern="^(json|csv)$"), app: AppState = Depends(state)) -> Response:
    session = app.manager.get(sid)
    with session.lock:
        world = _life(session)
        history = world.history.as_dict()
        if format == "csv":
            buffer = io.StringIO()
            writer = csv.writer(buffer, lineterminator="\n")
            writer.writerow(history)
            writer.writerows(zip(*history.values(), strict=True))
            content, media = buffer.getvalue(), "text/csv"
        else:
            data = {
                "universe": session.describe(),
                "origin": session.origin,
                "params": world.params.model_dump(),
                "actions": session.actions,
                "totals": dict(world.totals),
                "species": world.species.species,
                "history": history,
                "lineage": list(world.lineage.records.values()),
            }
            content, media = json.dumps(to_jsonable(data), indent=1), "application/json"
    headers = {"Content-Disposition": f'attachment; filename="universe-{sid}-step{world.step_count}.{format}"'}
    return Response(content, media_type=media, headers=headers)

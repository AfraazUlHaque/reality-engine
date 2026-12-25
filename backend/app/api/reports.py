"""Report downloads."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response

from ..simulation.universe import Universe
from ..storage import to_jsonable
from .deps import AppState, state

router = APIRouter(prefix="/api/reports", tags=["reports"])


def _universe_record(app: AppState, sid: str) -> dict[str, Any]:
    session = app.manager.get(sid)
    with session.lock:
        world = session.world
        if not isinstance(world, Universe):
            raise ValueError("reports are available for life universes")
        return to_jsonable(
            {
                "universe": session.describe(),
                "params": world.params.model_dump(),
                "actions": session.actions,
                "totals": dict(world.totals),
                "species": world.species.species,
                "history": world.history.as_dict(600),
                "survival": world.survival(),
            }
        )


@router.get("/{kind}/{key}")
def report(
    kind: str,
    key: str,
    format: str = Query("md", pattern="^(md|pdf|csv|json)$"),
    app: AppState = Depends(state),
) -> Response:
    from ..reports import FORMATS, KINDS, render_report  # matplotlib and reportlab load on first use

    if kind not in KINDS:
        raise ValueError(f"unknown report kind '{kind}'")
    record = _universe_record(app, key) if kind == "universe" else app.jobs.get(kind, key)
    content = render_report(kind, record, format)
    headers = {"Content-Disposition": f'attachment; filename="reality-engine-{kind}-{key}.{format}"'}
    return Response(content, media_type=FORMATS[format], headers=headers)

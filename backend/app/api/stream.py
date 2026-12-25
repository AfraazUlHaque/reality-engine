"""Live state of one universe, pushed whenever it changes."""

from __future__ import annotations

import asyncio
import contextlib
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from ..core.errors import NotFoundError
from .frames import universe_frame

router = APIRouter()
log = logging.getLogger(__name__)

FRAME_INTERVAL = 1 / 20
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "[::1]", "testserver"}


def origin_allowed(origin: str | None, host: str | None) -> bool:
    """Browsers send Origin; only pages served locally (or by us) may connect."""
    if not origin:
        return True  # not a browser page
    netloc = origin.split("://", 1)[-1]
    name = netloc.rsplit(":", 1)[0] if not netloc.endswith("]") else netloc
    return name in _LOCAL_HOSTS or netloc == host


@router.websocket("/ws/universes/{sid}")
async def stream_universe(socket: WebSocket, sid: str) -> None:
    if not origin_allowed(socket.headers.get("origin"), socket.headers.get("host")):
        await socket.close(code=4403, reason="cross-origin connection refused")
        return
    await socket.accept()
    manager = socket.app.state.engine.manager
    options = {"view": "rgba", "dirty": True, "visible": True}

    async def listen() -> None:
        while True:
            message = await socket.receive_json()
            if not isinstance(message, dict):
                continue
            if message.get("view") in ("rgba", "hidden"):
                options["view"] = message["view"]
                options["dirty"] = True
            if isinstance(message.get("visible"), bool):
                options["visible"] = message["visible"]

    listener = asyncio.create_task(listen())
    sent_version, last_event, world = -1, 0, None
    watched = None  # the session currently counting this viewer
    try:
        while not listener.done():
            session = manager.get(sid)
            wanted = session if options["visible"] else None
            if wanted is not watched:
                if watched:
                    watched.watchers -= 1
                if wanted:
                    wanted.watchers += 1
                watched = wanted
            if wanted and (session.version != sent_version or options["dirty"]):
                options["dirty"] = False
                sent_version = session.version
                if session.world is not world:  # first frame, or the universe was reset
                    world = session.world
                    # Include recent history; a new world numbers its events from zero again.
                    last_event = max(0, world.event_seq - 40) if session.kind == "life" else 0
                frame, last_event = await asyncio.to_thread(universe_frame, session, options["view"], last_event)
                await socket.send_bytes(frame)
            await asyncio.sleep(FRAME_INTERVAL)
    except NotFoundError:
        await socket.close(code=4404, reason="universe not found")
    except (WebSocketDisconnect, RuntimeError):
        pass  # the client went away
    finally:
        if watched:
            watched.watchers -= 1
        listener.cancel()
        with contextlib.suppress(asyncio.CancelledError, WebSocketDisconnect, RuntimeError, ValueError):
            await listener

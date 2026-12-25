"""Binary frames sent over the universe WebSocket.

Layout: 4-byte little-endian header length, UTF-8 JSON header, then the raw uint8
arrays listed in ``header["blobs"]`` in order.
"""

from __future__ import annotations

import json
import struct
from typing import Any

import numpy as np

from ..core.sessions import Session
from ..environments.cellular_automata.rules import PATCH
from ..storage import to_jsonable

RESOURCE_SCALE = 1.5  # field value mapped to 255
BIOMASS_SCALE = 2.0


def encode(header: dict[str, Any], blobs: list[tuple[str, np.ndarray]]) -> bytes:
    header = {**header, "blobs": [{"name": name, "shape": list(array.shape)} for name, array in blobs]}
    text = json.dumps(to_jsonable(header), separators=(",", ":")).encode("utf-8")
    return b"".join([struct.pack("<I", len(text)), text, *(np.ascontiguousarray(a).tobytes() for _, a in blobs)])


def _bytes(field: np.ndarray, scale: float) -> np.ndarray:
    return np.clip(field * (255.0 / scale) + 0.5, 0, 255).astype(np.uint8)


def universe_frame(session: Session, view: str, last_event: int) -> tuple[bytes, int]:
    """Encode the current state.  Returns the frame and the newest event number it holds."""
    with session.lock:
        world = session.world
        header: dict[str, Any] = {
            "type": "frame",
            "kind": session.kind,
            "sid": session.sid,
            "version": session.version,
            "step": world.step_count,
            "playing": session.playing,
            "speed": session.speed,
            "rate": round(session.measured_rate, 1),
        }
        if session.kind == "reaction":
            header["summary"] = world.summary()
            return encode(header, [("field", world.image())]), last_event

        summary = world.summary()
        events = [e for e in world.events if e["seq"] > last_event][-60:]
        newest = world.event_seq
        params = world.params
        header |= {
            "width": params.width,
            "height": params.height,
            "temperature": params.temperature,
            "temperature_gradient": params.temperature_gradient,
            "stats": summary["stats"],
            "totals": summary["totals"],
            "species": summary["species"],
            "disturbances": summary["disturbances"],
            "organisms": world.organisms(),
            "events": events,
            "patch": PATCH,
        }
        blobs = [
            ("resource", _bytes(world.resource, RESOURCE_SCALE)),
            ("obstacles", world.obstacles.astype(np.uint8)),
            ("biomass", _bytes(world.biomass, BIOMASS_SCALE)),
            ("bodies", world.bodies(view)),
        ]
        return encode(header, blobs), newest

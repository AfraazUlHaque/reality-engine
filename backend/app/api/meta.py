"""Health, configuration metadata and the cell rule's weights."""

from __future__ import annotations

import base64
import json
import time
from functools import lru_cache
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends

from .. import __version__
from ..environments.cellular_automata.rules import CHANNELS, GENES, HIDDEN, PATCH, WEIGHTS_PATH, load_default_nca
from ..environments.cellular_automata.targets import ARCHETYPE_INFO, ARCHETYPES, render_target
from ..environments.reaction_diffusion import PATTERNS
from ..organisms.genome import ARCHETYPE_HUES, TRAITS
from ..simulation.params import PRESETS, STRUCTURAL, UniverseParams
from .deps import AppState, state

router = APIRouter(prefix="/api", tags=["meta"])

INTERVENTIONS = {
    "meteor": "Destroy resources and organisms at a point; neighbours are torn",
    "bloom": "Add resources around a point",
    "damage": "Cut away part of one organism and watch it regenerate",
    "spawn": "Seed a new organism from a single cell",
    "wall": "Raise a rock barrier",
    "erase": "Remove rock",
    "drought": "Cut resource regrowth to 10% for 400 ticks",
    "heatwave": "Raise temperature by 0.4 for 300 ticks",
    "cull": "A plague removes about half of the organisms",
}


@router.get("/health")
def health(app: AppState = Depends(state)) -> dict[str, Any]:
    return {"status": "ok", "version": __version__, "uptime_seconds": round(time.time() - app.started, 1)}


@router.get("/meta")
def meta() -> dict[str, Any]:
    schema = UniverseParams.model_json_schema()["properties"]
    return {
        "version": __version__,
        "presets": {
            k: {**v, "params": UniverseParams.model_validate(v["params"]).model_dump()} for k, v in PRESETS.items()
        },
        "schema": schema,
        "structural": STRUCTURAL,
        "archetypes": [
            {"name": name, "description": ARCHETYPE_INFO[name], "hue": float(ARCHETYPE_HUES[i])}
            for i, name in enumerate(ARCHETYPES)
        ],
        "traits": [{"name": t.name, "low": t.low, "high": t.high, "description": t.description} for t in TRAITS],
        "patterns": PATTERNS,
        "interventions": INTERVENTIONS,
    }


def _encode(array: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(array).tobytes()).decode("ascii")


@lru_cache(maxsize=1)
def _cell_rule() -> dict[str, Any]:
    nca = load_default_nca()
    info_path = WEIGHTS_PATH.with_suffix(".json")
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else None
    targets = np.stack([render_target(name) for name in ARCHETYPES])
    return {
        "channels": CHANNELS,
        "patch": PATCH,
        "genes": GENES,
        "hidden": HIDDEN,
        "w1": _encode(nca.w1.astype("<f4")),
        "b1": _encode(nca.b1.astype("<f4")),
        "w2": _encode(nca.w2.astype("<f4")),
        "targets": _encode((np.clip(targets, 0, 1) * 255 + 0.5).astype(np.uint8)),
        "training": info,
    }


@router.get("/cells")
def cell_rule() -> dict[str, Any]:
    """Weights and target body plans, so the browser can grow organisms itself."""
    return _cell_rule()

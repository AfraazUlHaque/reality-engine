"""Write the reference output that the browser port of the cell rule is tested against.

Run after changing the rule or retraining the weights:  python scripts/make_nca_fixture.py
"""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.environments.cellular_automata.rules import (  # noqa: E402
    CHANNELS,
    GENES,
    HIDDEN,
    PATCH,
    load_default_nca,
    seed_states,
)

OUTPUT = ROOT / "frontend" / "src" / "lib" / "nca.fixture.json"
SETTINGS = {"fireRate": 1.0, "gain": 0.9, "rotationDeg": 20.0, "noise": 0.0}
STEPS = 5


def encode(array: np.ndarray) -> str:
    return base64.b64encode(np.ascontiguousarray(array, dtype="<f4").tobytes()).decode("ascii")


def main() -> None:
    nca = load_default_nca()
    genes = np.zeros((1, GENES), dtype=np.float32)
    genes[0, 0], genes[0, 1] = 0.7, 0.3  # a blend of two body plans
    rng = np.random.default_rng(7)

    state = seed_states(1)
    for _ in range(40):  # a partly grown body, so every part of the rule is exercised
        state = nca.step(state, genes, rng)

    after = state
    for _ in range(STEPS):
        after = nca.step(
            after,
            genes,
            rng,
            fire_rate=SETTINGS["fireRate"],
            gain=SETTINGS["gain"],
            rotation=float(np.deg2rad(SETTINGS["rotationDeg"])),
        )

    fixture = {
        "rule": {
            "channels": CHANNELS,
            "patch": PATCH,
            "genes": GENES,
            "hidden": HIDDEN,
            "w1": encode(nca.w1),
            "b1": encode(nca.b1),
            "w2": encode(nca.w2),
            "targets": "",
        },
        "genes": [float(g) for g in genes[0]],
        "settings": SETTINGS,
        "steps": STEPS,
        "before": encode(state[0]),
        "after": encode(after[0]),
    }
    OUTPUT.write_text(json.dumps(fixture) + "\n", encoding="utf-8")
    print(f"wrote {OUTPUT} ({OUTPUT.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()

"""Target body plans the cellular automaton is trained to grow.

Six original designs, drawn procedurally (no external artwork).  Each has its own
outline and internal colour anatomy so that an organism's appearance reflects the
state of its cells.  Images are (PATCH, PATCH, 4) with premultiplied alpha.
"""

from __future__ import annotations

from collections.abc import Callable

import numpy as np

from .rules import PATCH

ARCHETYPES = ("aster", "halo", "crescent", "quadra", "diatom", "trilobe")

ARCHETYPE_INFO = {
    "aster": "Five-armed radial form with a warm nucleus",
    "halo": "Ring-shaped membrane around a suspended nucleus",
    "crescent": "Curved forager with a bright leading eye-spot",
    "quadra": "Four-lobed cross with pale lobe tips",
    "diatom": "Elongated banded body",
    "trilobe": "Three fused buds around a dark core",
}

_SUPERSAMPLE = 4

Painter = Callable[[np.ndarray, np.ndarray], tuple[np.ndarray, np.ndarray]]


def _mix(a: tuple[float, float, float], b: tuple[float, float, float], t: np.ndarray) -> np.ndarray:
    t = np.clip(t, 0.0, 1.0)[..., None]
    return np.asarray(a) * (1 - t) + np.asarray(b) * t


def _aster(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r, theta = np.hypot(u, v), np.arctan2(v, u)
    mask = r < 0.54 + 0.2 * np.cos(5 * (theta + np.pi / 2))
    colour = _mix((1.0, 0.72, 0.18), (0.88, 0.18, 0.62), (r - 0.2) / 0.45)
    colour = np.where((r < 0.17)[..., None], (1.0, 0.96, 0.75), colour)
    return mask, colour


def _halo(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r = np.hypot(u, v)
    ring = (r > 0.36) & (r < 0.72)
    nucleus = r < 0.19
    colour = _mix((0.55, 0.98, 1.0), (0.08, 0.45, 0.9), (r - 0.38) / 0.32)
    colour = np.where(nucleus[..., None], (1.0, 0.45, 0.36), colour)
    bridge = (np.abs(v) < 0.07) & (r <= 0.38)
    colour = np.where((bridge & ~nucleus)[..., None], (0.3, 0.55, 0.75), colour)
    return ring | nucleus | bridge, colour


def _crescent(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r = np.hypot(u, v)
    mask = (r < 0.76) & (np.hypot(u - 0.42, v) > 0.5)
    colour = _mix((0.1, 0.85, 0.55), (0.02, 0.4, 0.55), (v + 0.6) / 1.2)
    colour = np.where((np.hypot(u + 0.45, v) < 0.14)[..., None], (0.95, 1.0, 0.7), colour)
    return mask, colour


def _quadra(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    r, theta = np.hypot(u, v), np.arctan2(v, u)
    mask = r < 0.3 + 0.46 * np.abs(np.cos(2 * theta)) ** 1.5
    colour = _mix((0.36, 0.2, 0.75), (0.68, 0.55, 1.0), r / 0.55)
    colour = np.where((r > 0.56)[..., None], (0.93, 0.88, 1.0), colour)
    colour = np.where((r < 0.15)[..., None], (1.0, 0.8, 0.3), colour)
    return mask, colour


def _diatom(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mask = (u / 0.82) ** 2 + (v / 0.42) ** 2 < 1.0
    band = np.cos(u * 3.0 * np.pi / 0.82) > 0.1
    colour = np.where(band[..., None], (1.0, 0.82, 0.86), (0.93, 0.28, 0.45))
    colour = np.where((np.abs(v) < 0.08)[..., None], (0.55, 0.08, 0.3), colour)
    return mask, colour


def _trilobe(u: np.ndarray, v: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    mask = np.hypot(u, v) < 0.3
    colour = np.full((*u.shape, 3), (0.55, 0.75, 0.08))
    for k in range(3):
        angle = -np.pi / 2 + k * 2 * np.pi / 3
        d = np.hypot(u - 0.39 * np.cos(angle), v - 0.39 * np.sin(angle))
        bud = d < 0.34
        mask |= bud
        colour = np.where(bud[..., None], _mix((0.98, 0.98, 0.45), (0.45, 0.72, 0.05), d / 0.34), colour)
    colour = np.where((np.hypot(u, v) < 0.17)[..., None], (0.12, 0.25, 0.12), colour)
    return mask, colour


_PAINTERS: dict[str, Painter] = {
    "aster": _aster,
    "halo": _halo,
    "crescent": _crescent,
    "quadra": _quadra,
    "diatom": _diatom,
    "trilobe": _trilobe,
}


def render_target(name: str) -> np.ndarray:
    """Anti-aliased premultiplied RGBA image of one archetype."""
    n = PATCH * _SUPERSAMPLE
    # Sample positions in [-1, 1], centred on the seed cell (index PATCH // 2).
    centres = (np.arange(n) + 0.5) / _SUPERSAMPLE - (PATCH // 2 + 0.5)
    u, v = np.meshgrid(centres / (PATCH / 2), centres / (PATCH / 2))
    mask, colour = _PAINTERS[name](u, v)
    rgba = np.concatenate([colour * mask[..., None], mask[..., None].astype(float)], axis=-1)
    rgba = rgba.reshape(PATCH, _SUPERSAMPLE, PATCH, _SUPERSAMPLE, 4).mean(axis=(1, 3))
    return rgba.astype(np.float32)


def render_all_targets() -> np.ndarray:
    """(GENES, 4, PATCH, PATCH) stack ordered like ``ARCHETYPES``."""
    return np.stack([render_target(n) for n in ARCHETYPES]).transpose(0, 3, 1, 2).astype(np.float32)

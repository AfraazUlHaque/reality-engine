"""The local cell-update rule (NumPy inference).

Every cell holds ``CHANNELS`` numbers: RGBA followed by hidden state.  A cell is
"alive" when some cell in its 3x3 neighbourhood has alpha above ``ALIVE``.
Each tick a living cell perceives its neighbourhood with four fixed filters
(identity, two Sobel gradients and a Laplacian), concatenates the organism's
morphology genes ``z`` and feeds the result through a two-layer network that
proposes a state change.  Cells fire asynchronously with probability
``fire_rate`` (Mordvintsev et al., "Growing Neural Cellular Automata", 2020).

The same rule is implemented three times and kept in step by tests:
here (NumPy, used by the simulator), ``training.py`` (PyTorch, used to fit the
weights) and ``frontend/src/lib/nca.ts`` (the in-browser specimen dish).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np

CHANNELS = 12
PATCH = 20
GENES = 6  # one morphology gene per body-plan archetype
HIDDEN = 96
ALIVE = 0.1
FEATURES = 4 * CHANNELS + GENES
STATE_LIMIT = 8.0  # numerical safety bound, far outside the trained range

WEIGHTS_PATH = Path(__file__).with_name("weights") / "nca_morphology.npz"

_SOBEL_X = np.array([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=np.float32) / 8.0
_LAPLACE = np.array([[1, 2, 1], [2, -12, 2], [1, 2, 1]], dtype=np.float32) / 16.0


def perception_kernels() -> np.ndarray:
    """The (4, 3, 3) perception filters: identity, Sobel x, Sobel y, Laplacian."""
    identity = np.zeros((3, 3), dtype=np.float32)
    identity[1, 1] = 1.0
    return np.stack([identity, _SOBEL_X, _SOBEL_X.T, _LAPLACE])


def seed_states(n: int) -> np.ndarray:
    """``n`` fresh patches (N, PATCH, PATCH, CHANNELS), each with one seed cell."""
    states = np.zeros((n, PATCH, PATCH, CHANNELS), dtype=np.float32)
    states[:, PATCH // 2, PATCH // 2, 3:] = 1.0
    return states


def _neighbourhood_max(padded_alpha: np.ndarray) -> np.ndarray:
    """3x3 max filter of an (N, P+2, P+2) array, returning (N, P, P)."""
    rows = np.maximum(padded_alpha[:, :-2], padded_alpha[:, 1:-1])
    np.maximum(rows, padded_alpha[:, 2:], out=rows)
    out = np.maximum(rows[:, :, :-2], rows[:, :, 1:-1])
    np.maximum(out, rows[:, :, 2:], out=out)
    return out


@dataclass(frozen=True)
class NeuralCA:
    """Trained weights plus the vectorised update rule."""

    w1: np.ndarray  # (FEATURES, HIDDEN)
    b1: np.ndarray  # (HIDDEN,)
    w2: np.ndarray  # (HIDDEN, CHANNELS)

    def __deepcopy__(self, memo: dict) -> NeuralCA:  # weights are immutable; share them
        return self

    def step(
        self,
        states: np.ndarray,
        genes: np.ndarray,
        rng: np.random.Generator,
        *,
        fire_rate: float = 0.5,
        gain: float = 1.0,
        rotation: float = 0.0,
        noise: float = 0.0,
    ) -> np.ndarray:
        """Advance a batch of patches by one tick.

        Args:
            states: (N, PATCH, PATCH, CHANNELS) float32 (channels last).
            genes: (N, GENES) morphology genes.
            rng: source of the asynchronous-update mask (and optional noise).
            fire_rate: probability that a living cell updates this tick.
            gain: multiplies the proposed state change.
            rotation: rotation of the perceived gradients, radians.  A genuine
                change of the interaction rule: patterns grow rotated.
            noise: standard deviation of noise added to hidden channels.
        """
        n = states.shape[0]
        if n == 0:
            return states.copy()
        side = PATCH + 2
        padded = np.zeros((n, side, side, CHANNELS), dtype=np.float32)
        padded[:, 1:-1, 1:-1] = states
        alive_before = _neighbourhood_max(padded[..., 3]) > ALIVE

        who, ys, xs = np.nonzero(alive_before)
        if who.size:
            flat = padded.reshape(-1, CHANNELS)  # a view: updates write into ``padded``
            centre = who * side * side + (ys + 1) * side + (xs + 1)
            nw, no, ne, we, cc, ea, sw, so, se = (
                flat.take(centre + dy * side + dx, axis=0) for dy in (-1, 0, 1) for dx in (-1, 0, 1)
            )
            # Stencils written with in-place updates: these are the hottest lines of the simulator.
            gx = ea - we
            gx += gx
            gx += ne
            gx -= nw
            gx += se
            gx -= sw
            gx *= 0.125
            gy = so - no
            gy += gy
            gy += sw
            gy -= nw
            gy += se
            gy -= ne
            gy *= 0.125
            lap = no + so
            lap += we
            lap += ea
            lap += lap
            lap += nw
            lap += ne
            lap += sw
            lap += se
            lap -= 12.0 * cc
            lap *= 0.0625
            if rotation != 0.0:
                c, s = np.float32(np.cos(rotation)), np.float32(np.sin(rotation))
                gx, gy = c * gx - s * gy, s * gx + c * gy
            features = np.concatenate((cc, gx, gy, lap, genes[who].astype(np.float32, copy=False)), axis=1)

            hidden = features @ self.w1 + self.b1
            np.maximum(hidden, 0.0, out=hidden)
            delta = hidden @ self.w2
            fires = rng.random(who.size) < fire_rate
            delta *= (gain * fires).astype(np.float32)[:, None]
            if noise > 0.0:
                delta[:, 4:] += rng.normal(0.0, noise, (who.size, CHANNELS - 4)).astype(np.float32)
            flat[centre] += delta

        alive = alive_before & (_neighbourhood_max(padded[..., 3]) > ALIVE)
        new = padded[:, 1:-1, 1:-1] * alive[..., None]
        np.clip(new, -STATE_LIMIT, STATE_LIMIT, out=new)
        return new

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(path, w1=self.w1, b1=self.b1, w2=self.w2)

    @classmethod
    def load(cls, path: Path) -> NeuralCA:
        with np.load(path) as data:
            w1, b1, w2 = (data[k].astype(np.float32) for k in ("w1", "b1", "w2"))
        if w1.shape != (FEATURES, HIDDEN) or w2.shape != (HIDDEN, CHANNELS):
            raise ValueError(f"{path} was trained for a different network shape: {w1.shape}")
        return cls(w1=w1, b1=b1, w2=w2)


@lru_cache(maxsize=1)
def load_default_nca() -> NeuralCA:
    """Load the weights shipped with the repository."""
    if not WEIGHTS_PATH.exists():
        raise FileNotFoundError(
            f"NCA weights not found at {WEIGHTS_PATH}. Train them with: python scripts/train_nca.py"
        )
    return NeuralCA.load(WEIGHTS_PATH)

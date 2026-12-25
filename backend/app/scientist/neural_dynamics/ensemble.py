"""A deep ensemble of small residual-change networks (Lakshminarayanan et al., 2017).

The networks learn the one-tick change ``y = x(t+1) - x(t)``, i.e. a discrete-time
(Euler-step) neural dynamics model.  All members are trained together as one
batched tensor computation, which is much faster on a CPU than a Python loop.
"""

from __future__ import annotations

import numpy as np
import torch

MEMBERS = 5
WIDTH = 32
WEIGHT_DECAY = 1e-3


class NeuralEnsemble:
    def __init__(self, seed: int, members: int = MEMBERS, width: int = WIDTH, epochs: int = 900) -> None:
        self.seed = seed
        self.members = members
        self.width = width
        self.epochs = epochs
        self._params: list[torch.Tensor] = []

    def _forward(self, x: torch.Tensor) -> torch.Tensor:
        w1, b1, w2, b2, w3, b3 = self._params
        h = torch.tanh(torch.baddbmm(b1, x, w1))
        h = torch.tanh(torch.baddbmm(b2, h, w2))
        return torch.baddbmm(b3, h, w3)

    def fit(self, x: np.ndarray, y: np.ndarray) -> NeuralEnsemble:
        generator = torch.Generator().manual_seed(self.seed)
        self.x_mean, self.x_std = x.mean(axis=0), x.std(axis=0) + 1e-9
        self.y_mean, self.y_std = float(y.mean()), float(y.std()) + 1e-12
        xs = torch.from_numpy(((x - self.x_mean) / self.x_std).astype(np.float32))
        ys = torch.from_numpy(((y - self.y_mean) / self.y_std).astype(np.float32))
        n, d, k, w = xs.shape[0], xs.shape[1], self.members, self.width

        def init(shape: tuple[int, ...], scale: float) -> torch.Tensor:
            return (torch.randn(shape, generator=generator) * scale).requires_grad_()

        self._params = [
            init((k, d, w), 1.0 / np.sqrt(d)),
            init((k, 1, w), 0.5),
            init((k, w, w), 1.0 / np.sqrt(w)),
            init((k, 1, w), 0.5),
            init((k, w, 1), 1.0 / np.sqrt(w)),
            init((k, 1, 1), 0.0),
        ]
        # Online bootstrap: each member sees its own Poisson resampling of the data.
        self._counts = np.random.default_rng(self.seed).poisson(1.0, (k, n)).astype(np.float32)
        weights = torch.from_numpy(self._counts)
        inputs = xs.expand(k, n, d)
        optimiser = torch.optim.Adam(self._params, lr=0.02, weight_decay=WEIGHT_DECAY)
        schedule = torch.optim.lr_scheduler.CosineAnnealingLR(optimiser, self.epochs, eta_min=5e-4)
        for _ in range(self.epochs):
            optimiser.zero_grad(set_to_none=True)
            error = (self._forward(inputs)[..., 0] - ys) ** 2
            loss = (error * weights).sum() / weights.sum() * k
            loss.backward()
            optimiser.step()
            schedule.step()
        self.noise_var = self._out_of_bag_error(x, y)
        return self

    def _out_of_bag_error(self, x: np.ndarray, y: np.ndarray) -> float:
        """Mean squared error on points a member never saw: an honest noise-plus-bias estimate."""
        held_out = self._counts == 0
        usable = held_out.any(axis=0)
        predictions = self.members_predict(x)
        mean = (predictions * held_out).sum(axis=0)[usable] / held_out.sum(axis=0)[usable]
        return float(np.mean((y[usable] - mean) ** 2))

    def members_predict(self, x: np.ndarray) -> np.ndarray:
        """(members, N) predictions."""
        xs = torch.from_numpy(((x - self.x_mean) / self.x_std).astype(np.float32))
        with torch.no_grad():
            out = self._forward(xs.expand(self.members, *xs.shape))[..., 0]
        return out.numpy().astype(np.float64) * self.y_std + self.y_mean

    def predict(self, x: np.ndarray) -> np.ndarray:
        return self.members_predict(x).mean(axis=0)

    @property
    def complexity(self) -> int:
        """Trainable weights per member."""
        return int(sum(p[0].numel() for p in self._params))

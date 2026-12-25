"""Fit the cellular automaton weights with backpropagation through time (PyTorch).

One network is shared by all body plans; the plan is selected by a one-hot gene
vector that every cell receives.  A sample pool teaches long-term stability, and
circular damage applied to pool samples teaches regeneration (the training recipe
of Mordvintsev et al., 2020, made conditional on the genes).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .rules import ALIVE, CHANNELS, FEATURES, GENES, HIDDEN, PATCH, NeuralCA, perception_kernels, seed_states
from .targets import render_all_targets

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class TrainingConfig:
    iterations: int = 6000
    batch_size: int = 8
    pool_per_plan: int = 48
    steps_min: int = 40
    steps_max: int = 64
    learning_rate: float = 2e-3
    damage_after: float = 0.25  # fraction of training before damage is introduced
    seed: int = 7
    checkpoint_every: int = 250


class TorchNCA(torch.nn.Module):
    """Differentiable twin of :class:`~.rules.NeuralCA`."""

    def __init__(self) -> None:
        super().__init__()
        self.fc1 = torch.nn.Linear(FEATURES, HIDDEN)
        self.fc2 = torch.nn.Linear(HIDDEN, CHANNELS, bias=False)
        torch.nn.init.zeros_(self.fc2.weight)
        kernels = torch.from_numpy(perception_kernels())  # (4, 3, 3)
        self.register_buffer("kernels", kernels.repeat(CHANNELS, 1, 1)[:, None])  # (4C, 1, 3, 3)

    @staticmethod
    def _alive(states: torch.Tensor) -> torch.Tensor:
        return F.max_pool2d(states[:, 3:4], 3, stride=1, padding=1) > ALIVE

    def forward(self, states: torch.Tensor, genes: torch.Tensor, fire_rate: float = 0.5) -> torch.Tensor:
        n = states.shape[0]
        before = self._alive(states)
        # Grouped convolution yields [channel0: 4 filters, channel1: 4 filters, ...]; reorder to
        # [all identity, all gx, all gy, all laplacian] to match the NumPy feature layout.
        perceived = F.conv2d(states, self.kernels, padding=1, groups=CHANNELS)
        perceived = perceived.view(n, CHANNELS, 4, PATCH, PATCH).permute(0, 2, 1, 3, 4)
        perceived = perceived.reshape(n, 4 * CHANNELS, PATCH, PATCH)
        gene_maps = genes[:, :, None, None].expand(n, GENES, PATCH, PATCH)
        features = torch.cat([perceived, gene_maps], dim=1).permute(0, 2, 3, 1)
        delta = self.fc2(F.relu(self.fc1(features))).permute(0, 3, 1, 2)
        fires = (torch.rand(n, 1, PATCH, PATCH) < fire_rate).to(delta.dtype)
        states = states + delta * fires
        return states * (before & self._alive(states)).to(states.dtype)

    def export(self) -> NeuralCA:
        with torch.no_grad():
            return NeuralCA(
                w1=self.fc1.weight.T.numpy().astype(np.float32).copy(),
                b1=self.fc1.bias.numpy().astype(np.float32).copy(),
                w2=self.fc2.weight.T.numpy().astype(np.float32).copy(),
            )

    def load_numpy(self, nca: NeuralCA) -> None:
        with torch.no_grad():
            self.fc1.weight.copy_(torch.from_numpy(nca.w1.T.copy()))
            self.fc1.bias.copy_(torch.from_numpy(nca.b1.copy()))
            self.fc2.weight.copy_(torch.from_numpy(nca.w2.T.copy()))


def _damage(states: torch.Tensor, rng: np.random.Generator) -> torch.Tensor:
    """Erase a random disc that overlaps the body."""
    yy, xx = np.mgrid[0:PATCH, 0:PATCH]
    cy, cx = rng.uniform(PATCH * 0.25, PATCH * 0.75, 2)
    radius = rng.uniform(2.5, 5.0)
    keep = torch.from_numpy(((yy - cy) ** 2 + (xx - cx) ** 2 > radius**2).astype(np.float32))
    return states * keep


def train(config: TrainingConfig, out_path: Path, resume: bool = False) -> dict[str, float]:
    """Train and write weights to ``out_path``; returns final metrics."""
    torch.manual_seed(config.seed)
    rng = np.random.default_rng(config.seed)
    model = TorchNCA()
    if resume and out_path.exists():
        model.load_numpy(NeuralCA.load(out_path))
        log.info("resumed from %s", out_path)

    targets = torch.from_numpy(render_all_targets())  # (G, 4, P, P)
    seed = torch.from_numpy(seed_states(1).transpose(0, 3, 1, 2).copy())  # channels first for torch
    pool = seed.repeat(GENES * config.pool_per_plan, 1, 1, 1)
    plan_of = np.repeat(np.arange(GENES), config.pool_per_plan)

    optimiser = torch.optim.Adam(model.parameters(), lr=config.learning_rate)
    schedule = torch.optim.lr_scheduler.MultiStepLR(
        optimiser, milestones=[int(config.iterations * 0.6), int(config.iterations * 0.85)], gamma=0.3
    )
    history: list[float] = []
    started = time.perf_counter()

    for it in range(1, config.iterations + 1):
        # Stratified batch: cycle through body plans so each is trained equally often.
        plans = np.array([(it * config.batch_size + j) % GENES for j in range(config.batch_size)])
        index = np.array([p * config.pool_per_plan + rng.integers(config.pool_per_plan) for p in plans], dtype=np.int64)
        states = pool[index].clone()
        genes = F.one_hot(torch.from_numpy(plan_of[index].copy()), GENES).float()

        with torch.no_grad():
            errors = ((states[:, :4] - targets[torch.from_numpy(plans)]) ** 2).mean(dim=(1, 2, 3))
        worst = int(torch.argmax(errors))
        states[worst] = seed[0]  # always keep learning to grow from a seed
        if it > config.damage_after * config.iterations:
            order = torch.argsort(errors).tolist()
            for j in [k for k in order if k != worst][:2]:  # damage the best-formed samples
                states[j] = _damage(states[j], rng)

        steps = int(rng.integers(config.steps_min, config.steps_max + 1))
        for _ in range(steps):
            states = model(states, genes)

        target = targets[torch.from_numpy(plans)]
        loss_each = ((states[:, :4] - target) ** 2).mean(dim=(1, 2, 3))
        overflow = F.relu(states.abs() - 1.5).mean()
        loss = loss_each.mean() + 0.02 * overflow

        optimiser.zero_grad()
        loss.backward()
        with torch.no_grad():  # per-tensor gradient normalisation stabilises long unrolls
            for p in model.parameters():
                if p.grad is not None:
                    p.grad /= p.grad.norm() + 1e-8
        optimiser.step()
        schedule.step()

        with torch.no_grad():
            ok = torch.isfinite(states).all(dim=3).all(dim=2).all(dim=1)
            states[~ok] = seed[0]
            pool[index] = states.detach()
        history.append(float(loss_each.mean()))

        if it % 50 == 0 or it == 1:
            recent = float(np.mean(history[-50:]))
            rate = (time.perf_counter() - started) / it
            log.info("iter %5d/%d  loss %.5f  %.2fs/iter", it, config.iterations, recent, rate)
        if it % config.checkpoint_every == 0 or it == config.iterations:
            model.export().save(out_path)

    return {
        "final_loss": float(np.mean(history[-100:])),
        "iterations": float(config.iterations),
        "seconds": time.perf_counter() - started,
    }

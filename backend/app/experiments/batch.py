"""An experiment: several methods and selection strategies compared over fixed seeds."""

from __future__ import annotations

from collections.abc import Callable
from itertools import product
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..evaluation.aggregate import run_record, summarise
from ..scientist.catalog import METHODS, STRATEGIES
from ..scientist.config import RunConfig
from ..scientist.problems import PROBLEMS, law_overrides

MAX_RUNS = 60


class ExperimentConfig(BaseModel):
    """Everything needed to repeat a comparison exactly."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field("Untitled experiment", min_length=1, max_length=80)
    problem: str = "metabolism"
    methods: list[str] = Field(default_factory=lambda: ["hybrid"], min_length=1, max_length=len(METHODS))
    strategies: list[str] = Field(default_factory=lambda: ["random", "active"], min_length=1, max_length=3)
    rounds: int = Field(8, ge=2, le=30)
    samples: int = Field(24, ge=4, le=100)
    noise: float = Field(0.05, ge=0.0, le=0.5)
    seeds: list[int] = Field(default_factory=lambda: [0, 1, 2], min_length=1, max_length=20)
    pool_size: int = Field(120, ge=30, le=400)
    neural: bool = True
    motifs: bool = True
    genetic: bool = True
    laws: dict[str, float] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _check(self) -> ExperimentConfig:
        if self.problem not in PROBLEMS:
            raise ValueError(f"unknown problem '{self.problem}'")
        for kind, chosen, known in (("method", self.methods, METHODS), ("strategy", self.strategies, STRATEGIES)):
            unknown = [c for c in chosen if c not in known]
            if unknown:
                raise ValueError(f"unknown {kind}: {', '.join(unknown)}")
        if len(set(self.seeds)) != len(self.seeds) or min(self.seeds) < 0:
            raise ValueError("seeds must be distinct and non-negative")
        law_overrides(self.laws)
        total = len(self.methods) * len(self.strategies) * len(self.seeds)
        if total > MAX_RUNS:
            raise ValueError(f"{total} runs requested; the limit is {MAX_RUNS} per experiment")
        return self

    def run_configs(self) -> list[RunConfig]:
        return [
            RunConfig(
                problem=self.problem,
                method=method,
                strategy=strategy,
                rounds=self.rounds,
                samples=self.samples,
                noise=self.noise,
                seed=seed,
                pool_size=self.pool_size,
                neural=self.neural,
                motifs=self.motifs,
                genetic=self.genetic,
                laws=law_overrides(self.laws),
            )
            for seed, method, strategy in product(self.seeds, self.methods, self.strategies)
        ]

    @property
    def ablation(self) -> str:
        off = [name for name in ("neural", "motifs", "genetic") if not getattr(self, name)]
        return "without " + ", ".join(off) if off else "none"


def run_batch(
    config: ExperimentConfig,
    progress: Callable[[dict[str, Any]], None] | None = None,
    cancelled: Callable[[], bool] | None = None,
) -> dict[str, Any]:
    from ..scientist.pipeline import DiscoveryRun

    runs = config.run_configs()
    records: list[dict[str, Any]] = []
    for i, run in enumerate(runs):
        if cancelled and cancelled():
            break
        current = {"method": run.method, "strategy": run.strategy, "seed": run.seed}

        def report(payload: dict[str, Any], done: int = i, current: dict[str, Any] = current) -> None:
            if progress:
                progress(
                    {
                        "done": done,
                        "total": len(runs),
                        "current": {**current, "round": payload["round"]},
                        "runs": records,
                    }
                )

        result = DiscoveryRun(run).execute(report, cancelled, detailed=False)
        if result.get("cancelled"):
            break
        records.append(run_record(run, result, config.ablation))
        if progress:
            progress({"done": i + 1, "total": len(runs), "current": current, "runs": records})
    return {
        "config": config.model_dump(),
        "planned_runs": len(runs),
        "runs": records,
        **(summarise(records) if records else {"summary": [], "curves": [], "comparisons": []}),
    }

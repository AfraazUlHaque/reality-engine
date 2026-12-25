"""Request bodies."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class UniverseCreate(_Body):
    kind: Literal["life", "reaction"] = "life"
    preset: str = "genesis"
    overrides: dict[str, Any] = Field(default_factory=dict)
    name: str = Field("", max_length=60)
    pattern: str = "coral"
    size: int = Field(128, ge=32, le=192)
    seed: int = Field(0, ge=0, le=2**31 - 1)


class Control(_Body):
    action: Literal["play", "pause", "step", "speed"]
    speed: float | None = Field(None, gt=0, le=240)
    ticks: int = Field(1, ge=1, le=2000)


class ParamsPatch(_Body):
    changes: dict[str, Any]


class Intervention(_Body):
    kind: str
    x: float = 0.0
    y: float = 0.0
    radius: float = Field(8.0, ge=1.0, le=64.0)
    organism_id: int | None = None
    archetype: str | None = None


class CloneRequest(_Body):
    changes: dict[str, Any] = Field(default_factory=dict)
    name: str = Field("", max_length=60)


class VariantSpec(_Body):
    label: str = Field(min_length=1, max_length=40)
    changes: dict[str, Any] = Field(default_factory=dict)


class MultiverseCreate(_Body):
    name: str = Field("Multiverse", max_length=60)
    preset: str = "genesis"
    overrides: dict[str, Any] = Field(default_factory=dict)
    from_universe: str | None = None
    variants: list[VariantSpec] = Field(min_length=2, max_length=4)


class RunRequest(_Body):
    problem: str = "metabolism"
    method: str = "hybrid"
    strategy: str = "active"
    rounds: int = Field(10, ge=2, le=30)
    samples: int = Field(24, ge=4, le=100)
    noise: float = Field(0.05, ge=0.0, le=0.5)
    seed: int = Field(0, ge=0, le=2**31 - 1)
    neural: bool = True
    motifs: bool = True
    genetic: bool = True
    laws: dict[str, float] = Field(default_factory=dict)
    universe_id: str | None = None  # study the laws of this live universe

"""Settings from environment variables (see .env.example).  Nothing here is secret."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    results_dir: Path
    frontend_dist: Path
    host: str
    port: int
    log_level: str
    max_universes: int
    public_demo: bool = False


def load_settings() -> Settings:
    data_dir = Path(os.environ.get("RE_DATA_DIR", REPO_ROOT / "data"))
    return Settings(
        data_dir=data_dir,
        results_dir=Path(os.environ.get("RE_RESULTS_DIR", REPO_ROOT / "research" / "results")),
        frontend_dist=REPO_ROOT / "frontend" / "dist",
        host=os.environ.get("RE_HOST", "127.0.0.1"),  # local only unless explicitly changed
        port=int(os.environ.get("RE_PORT", "8000")),
        log_level=os.environ.get("RE_LOG_LEVEL", "INFO").upper(),
        max_universes=int(os.environ.get("RE_MAX_UNIVERSES", "12")),
        public_demo=os.environ.get("RE_PUBLIC_DEMO", "") == "1",
    )

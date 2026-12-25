"""Shared server state, injected into routes."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from fastapi import Request

from ..core.config import Settings
from ..core.jobs import JobQueue
from ..core.sessions import SessionManager
from ..storage import JsonStore


@dataclass
class AppState:
    settings: Settings
    store: JsonStore
    manager: SessionManager
    jobs: JobQueue
    started: float = field(default_factory=time.time)


def state(request: Request) -> AppState:
    return request.app.state.engine

"""Live universes held in memory and advanced by one background thread.

A *group* (a multiverse) is advanced in lockstep: every member takes its tick
before any member takes the next one.
"""

from __future__ import annotations

import logging
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..environments.reaction_diffusion import GrayScott
from ..simulation.params import UniverseParams, preset_params
from ..simulation.universe import Universe
from .errors import NotFoundError

log = logging.getLogger(__name__)

World = Universe | GrayScott

# Universes nobody is looking at keep living, slowly, and leave the processor to other work.
UNWATCHED_SPEED = 2.0
# A public server has a fraction of a processor: a running job gets most of it.
SHARED_BUSY_SPEED = 0.5


@dataclass
class Session:
    sid: str
    world: World
    name: str
    preset: str = "genesis"
    group: str | None = None
    playing: bool = False
    speed: float = 15.0  # target ticks per second
    lock: threading.RLock = field(default_factory=threading.RLock)
    version: int = 0
    measured_rate: float = 0.0
    watchers: int = 0  # visible viewers of the live stream
    observed_at: float = float("-inf")  # last time its analytics were read
    created: float = field(default_factory=time.time)
    touched: float = field(default_factory=time.monotonic)
    next_due: float = 0.0
    origin: dict[str, Any] = field(default_factory=dict)  # how to rebuild the initial state
    actions: list[dict[str, Any]] = field(default_factory=list)  # interventions, for reproducibility

    @property
    def kind(self) -> str:
        return self.world.kind

    @property
    def ticks_per_step(self) -> int:
        return 8 if self.kind == "reaction" else 1

    def record(self, action: str, **details: Any) -> None:
        self.actions.append({"tick": self.world.step_count, "action": action, **details})
        self.version += 1

    def describe(self) -> dict[str, Any]:
        out: dict[str, Any] = {
            "id": self.sid,
            "kind": self.kind,
            "name": self.name,
            "preset": self.preset,
            "group": self.group,
            "playing": self.playing,
            "speed": self.speed,
            "measured_rate": round(self.measured_rate, 1),
            "step": self.world.step_count,
        }
        if isinstance(self.world, Universe):
            out["seed"] = self.world.params.seed
            out["population"] = self.world.pop.count
        return out


class SessionManager:
    def __init__(self, max_sessions: int = 12, *, shared: bool = False, max_step: int = 2000) -> None:
        self.max_sessions = max_sessions
        self.shared = shared  # a public server: nobody may hold a universe slot for ever
        self.max_step = max_step
        self.busy: Callable[[], bool] = lambda: False  # whether a job is computing right now
        self.sessions: dict[str, Session] = {}
        self._lock = threading.RLock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(self) -> None:
        if self._thread is None:
            self._stop.clear()
            self._thread = threading.Thread(target=self._run, name="universe-loop", daemon=True)
            self._thread.start()

    def shutdown(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)
            self._thread = None

    def _make_room(self, needed: int = 1) -> None:
        with self._lock:
            while len(self.sessions) + needed > self.max_sessions:
                idle = [s for s in self.sessions.values() if not s.playing and s.group is None]
                if idle:
                    del self.sessions[min(idle, key=lambda s: s.touched).sid]
                    continue
                # A multiverse leaves as a whole, and nothing anyone is watching leaves at all.
                units: dict[str, list[Session]] = {}
                for s in self.sessions.values():
                    units.setdefault(s.group or s.sid, []).append(s)
                unwatched = [u for u in units.values() if not any(m.watchers for m in u)] if self.shared else []
                if not unwatched:
                    raise ValueError(f"too many universes (limit {self.max_sessions}); delete one first")
                for member in min(unwatched, key=lambda u: max(m.touched for m in u)):
                    del self.sessions[member.sid]

    def add(self, session: Session) -> Session:
        with self._lock:
            self.sessions[session.sid] = session
        return session

    @staticmethod
    def new_id() -> str:
        return uuid.uuid4().hex[:10]

    def create_life(self, preset: str = "genesis", overrides: dict[str, Any] | None = None, name: str = "") -> Session:
        params = preset_params(preset, overrides)
        self._make_room()
        world = Universe(params)
        sid = self.new_id()
        session = Session(sid, world, name or f"Universe {sid[:4]}", preset=preset)
        session.origin = {"kind": "life", "params": params.model_dump()}
        return self.add(session)

    def create_reaction(self, pattern: str = "coral", size: int = 128, seed: int = 0, name: str = "") -> Session:
        self._make_room()
        world = GrayScott(size=size, pattern=pattern, seed=seed)
        sid = self.new_id()
        session = Session(sid, world, name or f"Reaction {pattern}", preset=pattern, speed=20.0)
        session.origin = {"kind": "reaction", "pattern": pattern, "size": world.size, "seed": seed}
        return self.add(session)

    def reset(self, sid: str) -> Session:
        session = self.get(sid)
        if session.group:
            raise ValueError("universes in a multiverse cannot be reset individually")
        with session.lock:
            origin = session.origin
            if origin["kind"] == "reaction":
                session.world = GrayScott(size=origin["size"], pattern=origin["pattern"], seed=origin["seed"])
            else:
                session.world = Universe(UniverseParams.model_validate(origin["params"]))
            session.actions.clear()
            session.playing = False
            session.version += 1
        return session

    def get(self, sid: str) -> Session:
        session = self.sessions.get(sid)
        if session is None:
            raise NotFoundError(f"universe '{sid}' not found")
        session.touched = time.monotonic()
        return session

    def group(self, gid: str) -> list[Session]:
        members = [s for s in self.sessions.values() if s.group == gid]
        if not members:
            raise NotFoundError(f"multiverse '{gid}' not found")
        return members

    def delete(self, sid: str) -> None:
        with self._lock:
            if self.sessions.pop(sid, None) is None:
                raise NotFoundError(f"universe '{sid}' not found")

    def ensure_capacity(self, needed: int) -> None:
        self._make_room(needed)

    # -- time --------------------------------------------------------------

    def control(self, sids: list[str], action: str, speed: float | None = None, ticks: int = 1) -> None:
        sessions = [self.get(s) for s in sids]
        if speed is not None:
            for s in sessions:
                s.speed = float(min(max(speed, 0.5), 240.0))
                s.version += 1  # viewers show the new setting even while paused
        if action == "play":
            now = time.perf_counter()
            for s in sessions:
                s.playing, s.next_due = True, now
                s.version += 1
        elif action == "pause":
            for s in sessions:
                s.playing = False
                s.version += 1
        elif action == "step":
            for s in sessions:
                s.playing = False
            for _ in range(min(max(ticks, 1), self.max_step)):
                for s in sessions:
                    self._advance(s)
        elif action != "speed":
            raise ValueError(f"unknown action '{action}'")

    def _advance(self, session: Session) -> None:
        with session.lock:
            session.world.step(session.ticks_per_step)
            session.version += 1

    def _units(self) -> list[list[Session]]:
        with self._lock:
            units: dict[str, list[Session]] = {}
            for s in self.sessions.values():
                if s.playing:
                    units.setdefault(s.group or s.sid, []).append(s)
        return list(units.values())

    def _run(self) -> None:
        while not self._stop.is_set():
            worked = False
            now = time.perf_counter()
            for unit in self._units():
                lead = unit[0]
                if now < lead.next_due:
                    continue
                watched = any(m.watchers or time.monotonic() - m.observed_at < 10 for m in unit)
                if self.shared and not watched:
                    lead.next_due = now + 0.5  # spend nothing on a world nobody is looking at
                    continue
                started = time.perf_counter()
                try:
                    for member in unit:
                        self._advance(member)
                except Exception:  # a broken universe is paused and reported, never silently retried
                    log.exception("simulation step failed", extra={"universe": lead.sid})
                    for member in unit:
                        member.playing = False
                    continue
                worked = True
                speed = lead.speed if watched else min(lead.speed, UNWATCHED_SPEED)
                if self.shared and self.busy():
                    speed = min(speed, SHARED_BUSY_SPEED)
                previous = lead.next_due
                lead.next_due = max(previous + 1.0 / speed, started - 0.25)
                interval = max(1.0 / speed, time.perf_counter() - started)
                for member in unit:
                    member.measured_rate = 0.9 * member.measured_rate + 0.1 / interval
            # Always yield briefly so request handlers can acquire the universe locks.
            time.sleep(0.001 if worked else 0.008)

"""A single background worker for long computations, and the records they leave.

One worker on purpose: these jobs are CPU-bound and would only slow each other
down, and the live simulation needs the remaining cores.
"""

from __future__ import annotations

import logging
import queue
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from ..storage import JsonStore, to_jsonable
from .errors import NotFoundError

log = logging.getLogger(__name__)

# job kind -> storage collection
COLLECTIONS = {"run": "runs", "experiment": "experiments", "trial": "trials"}


@dataclass
class Job:
    jid: str
    kind: str
    title: str
    config: dict[str, Any]
    status: str = "queued"  # queued | running | done | error | cancelled
    created: float = field(default_factory=time.time)
    finished: float | None = None
    progress: dict[str, Any] = field(default_factory=dict)
    result: dict[str, Any] | None = None
    error: str | None = None
    cancel: threading.Event = field(default_factory=threading.Event)

    def record(self) -> dict[str, Any]:
        """The full JSON-ready description of the job."""
        return {
            "id": self.jid,
            "kind": self.kind,
            "title": self.title,
            "config": self.config,
            "status": self.status,
            "created": self.created,
            "finished": self.finished,
            "error": self.error,
            "progress": self.progress if self.status in ("queued", "running") else {},
            "result": self.result,
        }

    def report(self, progress: dict[str, Any]) -> None:
        """Called by the worker; stores a private copy so readers never see it change."""
        self.progress = to_jsonable(progress)


Work = Callable[[Job], dict[str, Any]]


class JobQueue:
    """Runs submitted work in order and keeps every record, including past sessions'."""

    def __init__(
        self,
        store: JsonStore,
        headline: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
        keep: int | None = None,
    ) -> None:
        self.store = store
        self.keep = keep  # finished records retained of each kind; None keeps everything
        self.jobs: dict[str, Job] = {}
        self._headline = headline or (lambda record: {})
        self._queue: queue.Queue[tuple[Job, Work]] = queue.Queue()
        self._thread = threading.Thread(target=self._run, name="job-worker", daemon=True)
        self._thread.start()

    def submit(self, kind: str, title: str, config: dict[str, Any], work: Work) -> Job:
        if kind not in COLLECTIONS:
            raise ValueError(f"unknown job kind '{kind}'")
        job = Job(f"{kind}-{uuid.uuid4().hex[:10]}", kind, title, to_jsonable(config))
        self.jobs[job.jid] = job
        self._queue.put((job, work))
        return job

    # -- records -------------------------------------------------------------

    def get(self, kind: str, jid: str) -> dict[str, Any]:
        job = self.jobs.get(jid)
        if job is not None and job.kind == kind:
            return job.record()
        return self.store.load(COLLECTIONS[kind], jid)

    def list(self, kind: str) -> list[dict[str, Any]]:
        """Newest first, without the bulky progress and result."""
        collection = COLLECTIONS[kind]
        records = [job.record() for job in list(self.jobs.values()) if job.kind == kind]
        known = {r["id"] for r in records}
        for key in self.store.keys(collection):
            if key not in known:
                try:
                    records.append(self.store.load(collection, key))
                except (OSError, ValueError):
                    log.warning("unreadable record skipped", extra={"record": key})
        out = []
        for r in sorted(records, key=lambda r: r["created"], reverse=True):
            summary = {k: v for k, v in r.items() if k not in ("progress", "result")}
            summary["headline"] = self._headline(r) if r.get("result") else {}
            out.append(summary)
        return out

    def cancel(self, kind: str, jid: str) -> dict[str, Any]:
        job = self.jobs.get(jid)
        if job is None or job.kind != kind:
            raise NotFoundError(f"no {kind} '{jid}' is queued or running")
        job.cancel.set()
        if job.status == "queued":
            job.status, job.finished = "cancelled", time.time()
        return job.record()

    def delete(self, kind: str, jid: str) -> None:
        job = self.jobs.get(jid)
        if job is not None and job.status in ("queued", "running"):
            raise ValueError("cancel the job before deleting it")
        found = self.jobs.pop(jid, None) is not None
        try:
            self.store.delete(COLLECTIONS[kind], jid)
        except NotFoundError:
            if not found:
                raise

    # -- worker --------------------------------------------------------------

    def _run(self) -> None:
        while True:
            job, work = self._queue.get()
            if job.status != "queued":
                continue
            job.status = "running"
            log.info("job started", extra={"job": job.jid})
            try:
                job.result = to_jsonable(work(job))
                job.status = "cancelled" if job.cancel.is_set() else "done"
            except Exception as error:  # reported to the user through the job record
                log.exception("job failed", extra={"job": job.jid})
                job.status, job.error = "error", f"{type(error).__name__}: {error}"
            job.finished = time.time()
            log.info("job finished", extra={"job": job.jid, "status": job.status})
            try:
                self.store.save(COLLECTIONS[job.kind], job.jid, job.record())
            except OSError:
                log.exception("could not persist job", extra={"job": job.jid})
            else:
                self._prune(job.kind)

    def _prune(self, kind: str) -> None:
        if self.keep is None:
            return
        collection = COLLECTIONS[kind]
        for key in self.store.keys(collection)[self.keep :]:  # newest first
            self.jobs.pop(key, None)
            try:
                self.store.delete(collection, key)
            except (NotFoundError, OSError):
                log.warning("could not remove old record", extra={"record": key})

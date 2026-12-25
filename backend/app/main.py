"""Server entry point.

uvicorn app.main:create_app --factory --app-dir backend
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import __version__
from .api import experiments, meta, multiverse, reports, scientist, stream, universes
from .api.deps import AppState
from .api.stream import origin_allowed
from .core import demo
from .core.config import Settings, load_settings
from .core.errors import DemoLimit, NotFoundError
from .core.jobs import JobQueue
from .core.logs import configure_logging
from .core.sessions import SessionManager
from .storage import JsonStore

log = logging.getLogger(__name__)

LOOPBACK = ("127.0.0.1", "localhost", "::1")


def headline(record: dict[str, Any]) -> dict[str, Any]:
    """The one-line outcome shown in lists of runs, experiments and trials."""
    result = record["result"] or {}
    if record["kind"] == "run" and result.get("final"):
        final = result["final"]
        return {
            "ood_nrmse": final["ood_nrmse"],
            "term_f1": final["term_f1"],
            "recovered": final["recovered"],
            "expression": result["candidates"][0]["expression"],
        }
    if record["kind"] == "experiment":
        return {"runs": len(result.get("runs", [])), "planned": result.get("planned_runs")}
    if record["kind"] == "trial":
        return {
            "universes": result.get("completed_universes"),
            "variants": [v["label"] for v in result.get("variants", [])],
        }
    return {}


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    configure_logging(settings.log_level)
    store = JsonStore(settings.data_dir)
    manager = SessionManager(
        settings.max_universes,
        shared=settings.public_demo,
        max_step=demo.MAX_STEP_TICKS if settings.public_demo else 2000,
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        manager.start()
        log.info("reality engine ready", extra={"data": str(settings.data_dir), "version": __version__})
        yield
        manager.shutdown()

    app = FastAPI(title="Reality Engine", version=__version__, lifespan=lifespan)
    jobs = JobQueue(store, headline, keep=demo.MAX_KEPT_JOBS if settings.public_demo else None)
    manager.busy = lambda: any(job.status == "running" for job in list(jobs.jobs.values()))
    app.state.engine = AppState(settings, store, manager, jobs)

    # A local tool: refuse other host names (DNS rebinding) and cross-site writes.
    if settings.host in LOOPBACK:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"])

    @app.middleware("http")
    async def same_origin_writes(request: Request, call_next):
        if request.method not in ("GET", "HEAD", "OPTIONS") and not origin_allowed(
            request.headers.get("origin"), request.headers.get("host")
        ):
            return JSONResponse({"detail": "cross-origin request refused"}, status_code=403)
        if settings.public_demo and demo.forbidden(request.method, request.url.path):
            return JSONResponse({"detail": "not available in the public demo"}, status_code=403)
        return await call_next(request)

    @app.exception_handler(NotFoundError)
    async def not_found(_: Request, error: NotFoundError) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=404)

    @app.exception_handler(DemoLimit)
    async def demo_limit(_: Request, error: DemoLimit) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, status_code=429)

    @app.exception_handler(ValueError)
    async def bad_request(request: Request, error: ValueError) -> JSONResponse:
        log.info("request rejected", extra={"path": request.url.path, "reason": str(error).replace("\n", " ")})
        return JSONResponse({"detail": str(error)}, status_code=400)

    for router in (meta, universes, multiverse, scientist, experiments, reports, stream):
        app.include_router(router.router)

    _serve_frontend(app, settings.frontend_dist)
    return app


def _serve_frontend(app: FastAPI, dist: Path) -> None:
    """Serve the built interface when it exists (``npm run build``)."""
    index = dist / "index.html"
    if not index.is_file():
        return
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
    root = dist.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def interface(path: str) -> FileResponse:
        if path.startswith(("api/", "ws/")):
            raise NotFoundError(f"no such endpoint: /{path}")
        candidate = (dist / path).resolve()
        if path and candidate.is_file() and candidate.is_relative_to(root):
            return FileResponse(candidate)
        # Always revalidate the entry page: it names the hashed files of the current build.
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

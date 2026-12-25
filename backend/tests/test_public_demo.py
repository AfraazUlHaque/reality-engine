"""The limits of a public server, and their absence on a local one."""

import time
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from app.core import demo
from app.core.config import load_settings
from app.core.sessions import SessionManager
from app.main import create_app


@pytest.fixture
def public(tmp_path):
    settings = replace(load_settings(), data_dir=tmp_path, public_demo=True, host="0.0.0.0")
    with TestClient(create_app(settings)) as client:
        yield client


def test_shared_records_cannot_be_deleted_or_saved(public):
    for path in ("/api/scientist/runs/x", "/api/experiments/x", "/api/multiverse/trials/x", "/api/configs/x"):
        assert public.delete(path).status_code == 403
    assert public.post("/api/configs", json={"name": "mine"}).status_code == 403


def test_universes_and_reading_stay_open(public):
    created = public.post("/api/universes", json={"kind": "reaction", "size": 32})
    assert created.status_code == 201
    assert public.get("/api/scientist/runs").status_code == 200
    assert public.delete(f"/api/universes/{created.json()['id']}").status_code == 204


@pytest.mark.parametrize(
    ("path", "body"),
    [
        ("/api/scientist/runs", {"rounds": 30}),
        ("/api/experiments", {"seeds": [0, 1, 2, 3]}),
        ("/api/multiverse/trials", {"variants": [{"label": "a"}], "ticks": 6000}),
    ],
)
def test_oversized_jobs_are_declined(public, path, body):
    response = public.post(path, json=body)
    assert response.status_code == 429
    assert "public demo" in response.json()["detail"]


def test_queue_is_short():
    demo.check_queue(["done", "running"])
    with pytest.raises(demo.DemoLimit):
        demo.check_queue(["queued", "running"])


def test_shared_server_reclaims_the_oldest_unwatched_universe():
    manager = SessionManager(2, shared=True)
    first = manager.create_reaction(size=32)
    second = manager.create_reaction(size=32)
    first.playing = second.playing = True
    second.watchers = 1
    third = manager.create_reaction(size=32)
    assert set(manager.sessions) == {second.sid, third.sid}


def test_local_server_keeps_playing_universes():
    manager = SessionManager(1)
    manager.create_reaction(size=32).playing = True
    with pytest.raises(ValueError, match="too many universes"):
        manager.create_reaction(size=32)


def test_shared_server_computes_only_watched_universes():
    manager = SessionManager(2, shared=True)
    session = manager.create_reaction(size=32)
    session.playing = True
    manager.start()
    try:
        time.sleep(0.4)
        assert session.world.step_count == 0
        session.watchers = 1
        deadline = time.monotonic() + 10
        while session.world.step_count == 0 and time.monotonic() < deadline:
            time.sleep(0.05)
        assert session.world.step_count > 0
    finally:
        manager.shutdown()

"""The HTTP and WebSocket interface, against a real application with temporary storage."""

import json
import time

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

SMALL = {"width": 64, "height": 64, "initial_population": 8, "population_cap": 24, "seed": 3}


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        results_dir=tmp_path / "results",
        frontend_dist=tmp_path / "dist",
        host="127.0.0.1",
        port=8000,
        log_level="WARNING",
        max_universes=6,
    )


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as test_client:
        yield test_client


def _universe(client: TestClient) -> str:
    response = client.post("/api/universes", json={"preset": "genesis", "overrides": SMALL})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def _step(client: TestClient, sid: str, ticks: int) -> int:
    response = client.post(f"/api/universes/{sid}/control", json={"action": "step", "ticks": ticks})
    return response.json()["step"]


def _finished(client: TestClient, path: str) -> dict:
    deadline = time.monotonic() + 180
    while time.monotonic() < deadline:
        job = client.get(path).json()
        if job["status"] not in ("queued", "running"):
            return job
        time.sleep(0.2)
    raise AssertionError("the job did not finish")


def test_health_and_metadata(client):
    assert client.get("/api/health").json()["status"] == "ok"
    assert "presets" in client.get("/api/meta").json()
    assert client.get("/api/cells").status_code == 200


def test_universe_lifecycle_measurement_and_export(client):
    sid = _universe(client)
    assert _step(client, sid, 30) == 30
    organisms = client.get(f"/api/universes/{sid}/organisms").json()
    assert organisms
    detail = client.get(f"/api/universes/{sid}/organisms/{organisms[0]['id']}").json()
    assert detail["alive"] and detail["body"] and detail["body_hidden"]

    analytics = client.get(f"/api/universes/{sid}/analytics").json()
    assert analytics["step"] == 30 and len(analytics["energy"]) == len(analytics["generation"])
    export = client.get(f"/api/universes/{sid}/export?format=csv")
    assert export.status_code == 200 and "population" in export.text.splitlines()[0]
    for fmt, start in (("md", b"#"), ("csv", b""), ("json", b"{"), ("pdf", b"%PDF")):
        report = client.get(f"/api/reports/universe/{sid}?format={fmt}")
        assert report.status_code == 200, f"{fmt}: {report.text[:300]}"
        assert report.content.startswith(start)

    assert client.post(f"/api/universes/{sid}/reset").json()["step"] == 0
    assert client.delete(f"/api/universes/{sid}").status_code == 204
    assert client.get(f"/api/universes/{sid}").status_code == 404


def test_parameters_change_live_except_structural_ones(client):
    sid = _universe(client)
    changed = client.patch(f"/api/universes/{sid}/params", json={"changes": {"temperature": 1.3}})
    assert changed.json()["params"]["temperature"] == 1.3
    for changes in ({"width": 128}, {"obstacle_density": 0.2}, {"nonsense": 1}, {"temperature": 99}):
        assert client.patch(f"/api/universes/{sid}/params", json={"changes": changes}).status_code == 400, changes


def test_requests_from_other_sites_are_refused(client):
    body = {"preset": "genesis", "overrides": SMALL}
    assert client.post("/api/universes", json=body, headers={"Origin": "http://evil.example"}).status_code == 403
    assert client.get("/api/health", headers={"Host": "evil.example"}).status_code == 400
    assert client.post("/api/universes", json={"surprise": True}).status_code == 422


def test_multiverse_members_advance_in_lockstep(client):
    body = {
        "overrides": SMALL,
        "variants": [{"label": "plain", "changes": {}}, {"label": "hot", "changes": {"temperature": 1.5}}],
    }
    group = client.post("/api/multiverse", json=body).json()
    client.post(f"/api/multiverse/{group['id']}/control", json={"action": "step", "ticks": 20})
    history = client.get(f"/api/multiverse/{group['id']}/history").json()
    assert [h["step"] for h in history] == [20, 20]
    member = group["members"][0]["id"]
    client.post(f"/api/universes/{member}/control", json={"action": "step", "ticks": 1})
    assert [m["step"] for m in client.get(f"/api/multiverse/{group['id']}").json()["members"]] == [21, 21]
    assert client.delete(f"/api/multiverse/{group['id']}").status_code == 204

    bad = {"variants": [{"label": "a", "changes": {}}, {"label": "b", "changes": {"temperature": 99}}]}
    assert client.post("/api/multiverse", json=bad).status_code == 400
    assert client.get("/api/universes").json() == []  # nothing half-built is left behind


def test_clone_is_independent(client):
    sid = _universe(client)
    _step(client, sid, 10)
    copy = client.post(f"/api/universes/{sid}/clone", json={"changes": {"temperature": 1.4}}).json()
    assert copy["step"] == 10 and copy["params"]["temperature"] == 1.4
    _step(client, copy["id"], 5)
    assert client.get(f"/api/universes/{sid}").json()["step"] == 10


def test_stream_sends_binary_frames(client):
    sid = _universe(client)
    with client.websocket_connect(f"/ws/universes/{sid}") as socket:
        frame = socket.receive_bytes()
    assert len(frame) > 1000


def test_experiment_settings_are_saved_and_checked(client):
    saved = client.post("/api/configs", json={"name": "A", "seeds": [1, 2]}).json()
    assert client.get("/api/configs").json()[0]["id"] == saved["id"]
    assert client.delete(f"/api/configs/{saved['id']}").status_code == 204
    for bad in ({"methods": ["magic"]}, {"seeds": [1, 1]}, {"seeds": list(range(20)), "methods": ["sindy", "neural"]}):
        assert client.post("/api/configs", json=bad).status_code == 422, bad


def test_benchmark_files_are_served(client, settings):
    settings.results_dir.mkdir()
    (settings.results_dir / "study.json").write_text(json.dumps({"summary": []}), encoding="utf-8")
    (settings.results_dir / "broken.json").write_text("{", encoding="utf-8")
    assert client.get("/api/results").json() == {"study": {"summary": []}}


def test_bad_discovery_request_is_refused_before_queueing(client):
    assert client.post("/api/scientist/runs", json={"method": "oracle"}).status_code == 400
    assert client.post("/api/scientist/runs", json={"laws": {"drag": 50}}).status_code == 400
    assert client.get("/api/scientist/runs").json() == []


@pytest.mark.slow
def test_discovery_run_to_report(client):
    catalog = client.get("/api/scientist/catalog").json()
    assert [p["key"] for p in catalog["problems"]] == ["metabolism", "resource_field", "locomotion", "gray_scott"]
    body = {"problem": "locomotion", "method": "sindy", "rounds": 3, "samples": 16}
    job = client.post("/api/scientist/runs", json=body).json()
    done = _finished(client, f"/api/scientist/runs/{job['id']}")
    assert done["status"] == "done", done["error"]
    result = done["result"]
    assert result["final"]["ood_nrmse"] > 0 and result["predictions"]["ood"]["observed"]
    assert client.get("/api/scientist/runs").json()[0]["headline"]["expression"]
    report = client.get(f"/api/reports/run/{job['id']}?format=md").text
    assert result["candidates"][0]["expression"].split()[0] in report

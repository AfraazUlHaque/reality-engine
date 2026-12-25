"""Check that a running server works end to end, using only the standard library.

    python scripts/smoke_test.py http://localhost:8000

It assumes a public-demo server: it also checks that shared records cannot be deleted.
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:8000"


def call(path: str, body: object = None, method: str | None = None) -> tuple[int, bytes]:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(BASE + path, data, {"Content-Type": "application/json"}, method=method)
    try:
        with urllib.request.urlopen(request, timeout=90) as response:
            return response.status, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.read()


def expect(what: str, status: int, wanted: int, detail: bytes = b"") -> None:
    print(f"{'ok  ' if status == wanted else 'FAIL'} {what} ({status})")
    if status != wanted:
        sys.exit(detail.decode(errors="replace")[:800] or 1)


def wait_until_up(seconds: int = 180) -> None:
    deadline = time.monotonic() + seconds
    while True:
        try:
            if call("/api/health")[0] == 200:
                return
        except OSError:
            pass
        if time.monotonic() > deadline:
            sys.exit("the server did not come up")
        time.sleep(2)


def main() -> None:
    wait_until_up()
    status, page = call("/")
    expect("interface is served", status if b"Reality Engine" in page else 0, 200)
    for path in ("/api/meta", "/api/cells", "/api/results"):
        status, body = call(path)
        expect(path, status, 200, body)

    status, body = call("/api/universes", {"preset": "genesis"})
    expect("create a universe", status, 201, body)
    universe = json.loads(body)["id"]
    status, body = call(f"/api/universes/{universe}/control", {"action": "step", "ticks": 50})
    expect("advance it 50 ticks", status, 200, body)
    status, body = call(f"/api/universes/{universe}/control", {"action": "play"})
    expect("leave it running", status, 200, body)

    started = time.monotonic()
    status, body = call("/api/scientist/runs", {"method": "hybrid", "rounds": 10, "samples": 32})
    expect("start the largest investigation the demo allows", status, 202, body)
    run = json.loads(body)["id"]
    while True:
        try:
            status, body = call(f"/api/scientist/runs/{run}")
            record = json.loads(body) if status == 200 else {"status": "unreachable"}
        except OSError as error:  # a small host can stall while the numerical libraries first load
            print(f"     no answer yet ({error})")
            record = {"status": "running"}
        if record["status"] not in ("queued", "running"):
            break
        if time.monotonic() - started > 1500:
            sys.exit("the investigation took longer than 25 minutes")
        time.sleep(5)
    expect(f"investigation finished in {time.monotonic() - started:.0f} s", int(record["status"] == "done"), 1, body)

    status, body = call(f"/api/scientist/runs/{run}", method="DELETE")
    expect("deleting a shared record is refused", status, 403, body)


if __name__ == "__main__":
    main()

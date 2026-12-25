"""Scientific code must stay independent of the web layer."""

from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"
WEB = ("fastapi", "starlette", "uvicorn")


def test_science_does_not_import_the_web_layer():
    offenders = []
    for path in APP.rglob("*.py"):
        relative = path.relative_to(APP)
        if relative.parts[0] in ("api", "main.py"):
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            code = line.strip()
            if code.startswith(("import ", "from ")) and (any(w in code for w in WEB) or "app.api" in code):
                offenders.append(f"{relative}: {code}")
    assert not offenders, offenders

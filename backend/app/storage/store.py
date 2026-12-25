"""Results and configurations as readable JSON files under the data directory."""

from __future__ import annotations

import json
import math
import re
from dataclasses import asdict, is_dataclass
from pathlib import Path
from typing import Any

import numpy as np

from ..core.errors import NotFoundError

_SAFE_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")


def to_jsonable(value: Any) -> Any:
    """Plain Python data: NumPy types converted, non-finite numbers become null."""
    if isinstance(value, dict):
        return {str(k): to_jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple | set):
        return [to_jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return to_jsonable(value.tolist())
    if isinstance(value, bool | np.bool_):
        return bool(value)
    if isinstance(value, int | np.integer):
        return int(value)
    if isinstance(value, float | np.floating):
        return float(value) if math.isfinite(value) else None
    if is_dataclass(value) and not isinstance(value, type):
        return to_jsonable(asdict(value))
    if isinstance(value, Path):
        return str(value)
    return value


class JsonStore:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str, key: str) -> Path:
        if not _SAFE_ID.match(key) or not _SAFE_ID.match(collection):
            raise ValueError(f"invalid identifier '{key}'")
        return self.root / collection / f"{key}.json"

    def save(self, collection: str, key: str, data: Any) -> None:
        path = self._path(collection, key)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(".tmp")
        temporary.write_text(json.dumps(to_jsonable(data)), encoding="utf-8")
        temporary.replace(path)

    def load(self, collection: str, key: str) -> Any:
        path = self._path(collection, key)
        if not path.exists():
            raise NotFoundError(f"{collection}/{key} not found")
        return json.loads(path.read_text(encoding="utf-8"))

    def keys(self, collection: str) -> list[str]:
        folder = self.root / collection
        if not folder.is_dir():
            return []
        return [p.stem for p in sorted(folder.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)]

    def delete(self, collection: str, key: str) -> None:
        path = self._path(collection, key)
        if not path.exists():
            raise NotFoundError(f"{collection}/{key} not found")
        path.unlink()

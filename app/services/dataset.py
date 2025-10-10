import json
import os
from functools import lru_cache
from pathlib import Path
from threading import RLock
from typing import Any, Dict, List, Tuple

from app.config import SETTINGS


_mtime_lock = RLock()
_last_mtime: float | None = None


def _data_path() -> Path:
    return Path(SETTINGS.paths.quotes_dataset)


@lru_cache(maxsize=1)
def _load_dataset_cached() -> Tuple[List[Dict[str, Any]], float]:
    path = _data_path()
    if not path.exists():
        return ([], 0.0)
    items: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                items.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    mtime = path.stat().st_mtime
    return (items, mtime)


def get_dataset() -> List[Dict[str, Any]]:
    """Return the quotes dataset loaded into memory.

    Uses an LRU cache and checks file modification time. If the file has
    changed since the last load, the cache is cleared and data is reloaded.
    """
    global _last_mtime
    path = _data_path()
    if not path.exists():
        return []

    current_mtime = path.stat().st_mtime
    with _mtime_lock:
        if _last_mtime is None:
            # First access: load and set mtime
            items, mtime = _load_dataset_cached()
            _last_mtime = mtime
            return items

        if current_mtime != _last_mtime:
            # Invalidate cache and reload
            _load_dataset_cached.cache_clear()  # type: ignore[attr-defined]
            items, mtime = _load_dataset_cached()
            _last_mtime = mtime
            return items

    # Return cached
    items, _ = _load_dataset_cached()
    return items



"""JSON-file storage for RFP jobs.

Data lives on disk as one JSON file per job. Every write is guarded by a
``filelock`` so concurrent background jobs / API reads never corrupt a file.
No abstract base class, no users table (there is no auth).
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Optional

from filelock import FileLock

from app.core.config import settings


class JSONFileStorage:
    """Reads and writes ``<job_id>.json`` files under ``data/rfp_jobs/``."""

    def __init__(self, base_dir: Path):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)

    def _path(self, job_id: str) -> Path:
        return self.base_dir / f"{job_id}.json"

    def _lock_path(self, job_id: str) -> Path:
        return self.base_dir / f"{job_id}.lock"

    def exists(self, job_id: str) -> bool:
        return self._path(job_id).exists()

    def read(self, job_id: str) -> Optional[dict[str, Any]]:
        path = self._path(job_id)
        if not path.exists():
            return None
        with FileLock(str(self._lock_path(job_id))):
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)

    def write(self, job_id: str, data: dict[str, Any]) -> None:
        path = self._path(job_id)
        with FileLock(str(self._lock_path(job_id))):
            tmp = path.with_suffix(".json.tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, default=str)
            tmp.replace(path)  # atomic on POSIX

    def update(self, job_id: str, mutate) -> Optional[dict[str, Any]]:
        """Read-modify-write under a single lock.

        ``mutate`` receives the current dict and returns the updated dict.
        """
        path = self._path(job_id)
        with FileLock(str(self._lock_path(job_id))):
            if not path.exists():
                return None
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            data = mutate(data)
            tmp = path.with_suffix(".json.tmp")
            with tmp.open("w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, default=str)
            tmp.replace(path)
            return data


_storage: Optional[JSONFileStorage] = None


def get_storage() -> JSONFileStorage:
    """Return the process-wide storage singleton."""
    global _storage
    if _storage is None:
        _storage = JSONFileStorage(settings.rfp_jobs_path)
    return _storage

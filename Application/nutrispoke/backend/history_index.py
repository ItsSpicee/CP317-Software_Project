"""Bounded, metadata-invalidated indexes over JSON history; no new saved format.

Only record IDs are cached, never mutable JSON objects. Directory manifests also
detect in-place edits, replacements, deletions, and files added by another tab.
"""

import json
import os
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path


def _signature(stat) -> tuple[int, ...]:
    return (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)


def file_signature(path: Path) -> tuple[int, ...] | None:
    try:
        return _signature(path.stat())
    except FileNotFoundError:
        return None


def directory_manifest(folder: Path, pattern: str) -> tuple:
    """Use scandir's cached metadata instead of opening each history file."""
    try:
        with os.scandir(folder) as entries:
            return tuple(sorted(
                (entry.name, _signature(entry.stat())) for entry in entries
                if fnmatchcase(entry.name, pattern) and entry.is_file()
            ))
    except FileNotFoundError:
        return ()


@lru_cache(maxsize=2048)
def _record_ids(path: str, signature: tuple, collection: str | None, key: str) -> tuple[str, ...]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Saved history must contain an object.")
    rows = data.get(collection, []) if collection else [data]
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Saved history contains invalid records.")
    return tuple(row[key] for row in rows if isinstance(row.get(key), str))


@lru_cache(maxsize=16)
def _index(folder: str, manifest: tuple, collection: str | None, key: str, skip_invalid: bool) -> dict[str, str]:
    result = {}
    for name, signature in manifest:
        path = Path(folder) / name
        try:
            for record_id in _record_ids(str(path), signature, collection, key):
                result.setdefault(record_id, name)
        except (OSError, ValueError, UnicodeError):
            if not skip_invalid:
                raise
    return result


def find_record(folder: Path, pattern: str, record_id: str, *, collection: str | None, key: str,
                skip_invalid: bool = False) -> Path | None:
    manifest = directory_manifest(folder, pattern)
    name = _index(str(folder), manifest, collection, key, skip_invalid).get(record_id)
    return folder / name if name else None


def record_has_id(path: Path, record_id: str, *, key: str) -> bool:
    signature = file_signature(path)
    if signature is None:
        return False
    try:
        return record_id in _record_ids(str(path), signature, None, key)
    except (OSError, ValueError, UnicodeError):
        return False

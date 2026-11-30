"""
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      history_index.py
Purpose:     Bounded, metadata-invalidated indexes over JSON history; no new
             saved format.

Description:
    Only record IDs are cached, never mutable JSON objects. Directory manifests
    also detect in-place edits, replacements, deletions, and files added by
    another tab.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
"""

import json
import os
from fnmatch import fnmatchcase
from functools import lru_cache
from pathlib import Path


def _signature(stat) -> tuple[int, ...]:
    """Extract file metadata used to invalidate cached history.

    Args:
        stat: Filesystem stat result describing the current file.

    Returns:
        Modification time, change time, size, and inode metadata.
    """
    return (stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size, stat.st_ino)


def file_signature(path: Path) -> tuple[int, ...] | None:
    """Read a file's cache signature if it exists.

    Args:
        path: Filesystem path of the JSON file or history record.

    Returns:
        The metadata signature, or None if the file is missing.
    """
    try:
        return _signature(path.stat())
    except FileNotFoundError:
        return None


def directory_manifest(folder: Path, pattern: str) -> tuple:
    """Collect sorted names and cache signatures of matching files.

    Args:
        folder: Directory containing the history records to inspect.
        pattern: Filename glob used to select history records.

    Returns:
        Matching filename/signature pairs, or an empty tuple for a missing
        folder.
    """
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
    """Read and cache string IDs from a history object or collection.

    Args:
        path: Filesystem path of the JSON file or history record.
        signature: File metadata included in the cache key to detect changes.
        collection: Name of the record-list field, or None to inspect the top-
            level object.
        key: Field containing the record identifier.

    Returns:
        The string record IDs found under the requested key.

    Raises:
        ValueError: If a history record is malformed and invalid records are
            not being skipped.
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Saved history must contain an object.")
    rows = data.get(collection, []) if collection else [data]
    if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
        raise ValueError("Saved history contains invalid records.")
    return tuple(row[key] for row in rows if isinstance(row.get(key), str))


@lru_cache(maxsize=16)
def _index(folder: str, manifest: tuple, collection: str | None, key: str, skip_invalid: bool) -> dict[str, str]:
    """Build a cached mapping from record IDs to history filenames.

    Args:
        folder: Directory containing the history records to inspect.
        manifest: Sorted filename/signature pairs used to invalidate the
            history index.
        collection: Name of the record-list field, or None to inspect the top-
            level object.
        key: Field containing the record identifier.
        skip_invalid: Whether unreadable or malformed history files should be
            skipped.

    Returns:
        A mapping from each ID to the first matching filename in the manifest.

    Raises:
        ValueError: If a history record is malformed and invalid records are
            not being skipped.
    """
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
    """Find the first history file containing a requested record ID.

    Args:
        folder: Directory containing the history records to inspect.
        pattern: Filename glob used to select history records.
        record_id: Record identifier to locate.
        collection: Name of the record-list field, or None to inspect the top-
            level object.
        key: Field containing the record identifier.
        skip_invalid: Whether unreadable or malformed history files should be
            skipped.

    Returns:
        The matching file path, or None if no record matches.

    Raises:
        ValueError: If a history record is malformed and invalid records are
            not being skipped.
    """
    manifest = directory_manifest(folder, pattern)
    name = _index(str(folder), manifest, collection, key, skip_invalid).get(record_id)
    return folder / name if name else None


def record_has_id(path: Path, record_id: str, *, key: str) -> bool:
    """Check whether a readable JSON object contains the requested ID.

    Args:
        path: Filesystem path of the JSON file or history record.
        record_id: Record identifier to locate.
        key: Field containing the record identifier.

    Returns:
        True if the record matches; False for missing, unreadable, or invalid
        data.
    """
    signature = file_signature(path)
    if signature is None:
        return False
    try:
        return record_id in _record_ids(str(path), signature, None, key)
    except (OSError, ValueError, UnicodeError):
        return False

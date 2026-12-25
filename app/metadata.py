"""meta.json persistence and reconciliation with the image files on disk."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import weakref
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, TypedDict

from app.paths import has_image_extension, is_direct_child, is_hidden, natural_sort_key

META_FILENAME = "meta.json"


class _LockBox:
    """Weak-referenceable container for a reentrant per-work lock."""

    __slots__ = ("lock", "__weakref__")

    def __init__(self) -> None:
        self.lock = threading.RLock()


_LOCK_GUARD = threading.Lock()
_WORK_LOCKS: weakref.WeakValueDictionary[Path, _LockBox] = (
    weakref.WeakValueDictionary()
)


@contextmanager
def work_lock(work_dir: Path) -> Iterator[None]:
    """Serialize filesystem metadata updates for a single work directory.

    The lock is reentrant within a thread and must not be held across awaits.
    """
    key = work_dir.resolve()
    with _LOCK_GUARD:
        box = _WORK_LOCKS.get(key)
        if box is None:
            box = _LockBox()
            _WORK_LOCKS[key] = box
    with box.lock:
        yield


class WorkMeta(TypedDict):
    """Contents of meta.json."""

    title: str
    order: list[str]


def scan_image_files(work_dir: Path) -> set[str]:
    """Return supported image filenames directly inside work_dir."""
    root = work_dir.resolve()
    return {
        entry.name
        for entry in root.iterdir()
        if not is_hidden(entry.name)
        and entry.is_file()
        and has_image_extension(entry.name)
        # Ensure symlinks do not escape work_dir or point into subdirectories
        and is_direct_child(root, entry)
    }


def merge_order(preferred: Iterable[Any], actual_files: set[str]) -> list[str]:
    """Order actual_files by preferred, then append the rest in natural order.

    Duplicates and entries that are not in actual_files are dropped.
    """
    kept = dict.fromkeys(
        name for name in preferred if isinstance(name, str) and name in actual_files
    )
    return [*kept, *sorted(actual_files - kept.keys(), key=natural_sort_key)]


def write_meta(work_dir: Path, meta: WorkMeta) -> None:
    """Atomically write meta.json inside work_dir."""
    payload = json.dumps(meta, ensure_ascii=False, indent=2) + "\n"

    fd, tmp_name = tempfile.mkstemp(prefix=".meta_", suffix=".tmp", dir=str(work_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(payload)
        os.replace(tmp_name, work_dir / META_FILENAME)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def _decode_meta(raw: bytes) -> str:
    """Decode meta.json saved as UTF-8/16/32 or, by Japanese Windows editors, CP932."""
    try:
        return raw.decode(json.detect_encoding(raw))
    except UnicodeDecodeError:
        return raw.decode("cp932")


def _read_meta(work_dir: Path) -> dict[str, Any]:
    """Read raw meta.json, returning {} when it is missing or corrupted."""
    meta_path = work_dir / META_FILENAME
    if not meta_path.is_file():
        return {}
    try:
        loaded = json.loads(_decode_meta(meta_path.read_bytes()))
    except (OSError, ValueError):  # ValueError covers both bad JSON and bad encoding
        return {}
    return loaded if isinstance(loaded, dict) else {}


def sync_work_meta(work_dir: Path) -> WorkMeta:
    """Read meta.json and reconcile it with the image files on disk.

    - Creates meta.json using natural sort if missing or corrupted.
    - Removes entries whose files no longer exist.
    - Appends newly added files at the end in natural sort order.
    """
    root = work_dir.resolve()
    with work_lock(root):
        stored = _read_meta(root)
        stored_title = stored.get("title")
        stored_order = stored.get("order")

        title = stored_title.strip() if isinstance(stored_title, str) else ""
        meta: WorkMeta = {
            "title": title or root.name,
            "order": merge_order(
                stored_order if isinstance(stored_order, list) else [],
                scan_image_files(root),
            ),
        }

        if stored_title != meta["title"] or stored_order != meta["order"]:
            write_meta(root, meta)
        return meta

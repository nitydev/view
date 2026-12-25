"""Listing, reading, and reordering works (one work = one directory)."""

from __future__ import annotations

from pathlib import Path
from typing import Any
from urllib.parse import quote

from app.errors import InvalidRequestError
from app.metadata import (
    WorkMeta,
    merge_order,
    scan_image_files,
    sync_work_meta,
    work_lock,
    write_meta,
)
from app.paths import (
    is_hidden,
    natural_sort_key,
    resolve_work_dir,
    validate_path_segment,
)


def build_image_url(work_id: str, filename: str) -> str:
    """Build URL path for an image resource."""
    return f"/images/{quote(work_id, safe='')}/{quote(filename, safe='')}"


def image_entries(work_id: str, filenames: list[str]) -> list[dict[str, str]]:
    """Build the API representation of a list of images."""
    return [
        {"filename": name, "url": build_image_url(work_id, name)} for name in filenames
    ]


def build_work_detail(work_id: str, meta: WorkMeta) -> dict[str, Any]:
    """Build the API detail payload for a work from its metadata."""
    order = meta["order"]
    return {
        "id": work_id,
        "title": meta["title"],
        "count": len(order),
        "images": image_entries(work_id, order),
    }


def _find_work_dirs(works_dir: Path) -> list[Path]:
    """Return work directories in natural order, ignoring symlinks that redirect or escape."""
    root = works_dir.resolve()
    if not root.is_dir():
        return []

    work_dirs: list[Path] = []
    for entry in root.iterdir():
        if is_hidden(entry.name) or not entry.is_dir():
            continue
        try:
            resolved = entry.resolve()
        except OSError:
            continue
        if resolved != root / entry.name:
            continue
        work_dirs.append(resolved)
    return sorted(work_dirs, key=lambda path: natural_sort_key(path.name))


def _summarize_work(work_dir: Path) -> dict[str, Any]:
    meta = sync_work_meta(work_dir)
    order = meta["order"]
    return {
        "id": work_dir.name,
        "title": meta["title"],
        "count": len(order),
        "thumbnail": build_image_url(work_dir.name, order[0]) if order else None,
    }


def list_works(works_dir: Path) -> list[dict[str, Any]]:
    """Return metadata summaries for all works in works_dir."""
    return [_summarize_work(work_dir) for work_dir in _find_work_dirs(works_dir)]


def get_work_detail(works_dir: Path, work_id: str) -> dict[str, Any]:
    """Return synced metadata and sorted image list for a single work."""
    work_dir = resolve_work_dir(works_dir, work_id)
    meta = sync_work_meta(work_dir)
    return build_work_detail(work_dir.name, meta)


def update_work_order(
    works_dir: Path,
    work_id: str,
    new_order: list[str],
    title: str | None = None,
) -> dict[str, Any]:
    """Persist an updated image order (and optional title) into meta.json."""
    work_dir = resolve_work_dir(works_dir, work_id)
    with work_lock(work_dir):
        current_title = sync_work_meta(work_dir)["title"]
        actual_files = scan_image_files(work_dir)

        for name in new_order:
            validate_path_segment(name, "filename")
            if name not in actual_files:
                raise InvalidRequestError(
                    f"Image '{name}' does not exist in work '{work_id}'."
                )

        updated_meta: WorkMeta = {
            "title": (title or "").strip() or current_title,
            # Also keeps files missing from the request (e.g. concurrent additions)
            "order": merge_order(new_order, actual_files),
        }
        write_meta(work_dir, updated_meta)
        return build_work_detail(work_dir.name, updated_meta)

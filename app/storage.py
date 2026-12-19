"""DB-less filesystem storage, natural sort, meta.json sync, and path safety."""

from __future__ import annotations

import io
import json
import os
import re
import tempfile
from pathlib import Path
from typing import Any
from urllib.parse import quote

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".gif"}
)
META_FILENAME = "meta.json"

_NATURAL_SPLIT_RE = re.compile(r"(\d+)")
_UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def natural_sort_key(text: str) -> tuple[list[tuple[int, int | str]], str]:
    """Generate a natural sort key so '2.jpg' comes before '10.jpg'."""
    parts: list[tuple[int, int | str]] = []
    for chunk in _NATURAL_SPLIT_RE.split(text):
        if not chunk:
            continue
        if chunk.isdigit():
            parts.append((0, int(chunk)))
        else:
            parts.append((1, chunk.lower()))
    return (parts, text)


def validate_path_segment(segment: str, label: str = "path") -> str:
    """Validate that a single path segment contains no traversal characters."""
    if (
        not segment
        or segment in (".", "..")
        or "/" in segment
        or "\\" in segment
        or "\x00" in segment
        or Path(segment).name != segment
    ):
        raise HTTPException(status_code=400, detail=f"Invalid {label}.")
    return segment


def resolve_work_dir(works_dir: Path, work_id: str) -> Path:
    """Resolve and verify a work directory strictly inside works_dir."""
    validate_path_segment(work_id, "work_id")
    if work_id.startswith("."):
        raise HTTPException(status_code=404, detail="Work not found.")

    root = works_dir.resolve()
    candidate = (root / work_id).resolve()

    if not candidate.is_relative_to(root) or candidate == root or candidate.parent != root:
        raise HTTPException(status_code=403, detail="Access denied.")

    if not candidate.is_dir():
        raise HTTPException(status_code=404, detail="Work not found.")

    return candidate


def resolve_image_path(works_dir: Path, work_id: str, filename: str) -> Path:
    """Resolve and verify an image file strictly inside the target work directory."""
    work_dir = resolve_work_dir(works_dir, work_id)
    validate_path_segment(filename, "filename")

    if filename.startswith(".") or Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=404, detail="Image not found.")

    candidate = (work_dir / filename).resolve()
    if not candidate.is_relative_to(work_dir) or candidate.parent != work_dir:
        raise HTTPException(status_code=403, detail="Access denied.")

    if not candidate.is_file():
        raise HTTPException(status_code=404, detail="Image not found.")

    return candidate


def _scan_image_files(work_dir: Path) -> set[str]:
    """Scan supported image filenames directly inside work_dir."""
    files: set[str] = set()
    for entry in work_dir.iterdir():
        if entry.name.startswith("."):
            continue
        if not entry.is_file():
            continue
        if entry.suffix.lower() in ALLOWED_EXTENSIONS:
            # Ensure symlinks do not escape work_dir
            resolved = entry.resolve()
            if resolved.is_relative_to(work_dir):
                files.add(entry.name)
    return files


def _write_meta_atomic(work_dir: Path, meta: dict[str, Any]) -> None:
    """Atomically write meta.json inside work_dir."""
    meta_path = work_dir / META_FILENAME
    payload = json.dumps(meta, ensure_ascii=False, indent=2) + "\n"

    fd, tmp_name = tempfile.mkstemp(prefix=".meta_", suffix=".tmp", dir=str(work_dir))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fp:
            fp.write(payload)
        os.replace(tmp_name, meta_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def sync_work_meta(work_dir: Path) -> dict[str, Any]:
    """Read and reconcile meta.json with actual image files on disk.

    - Creates meta.json using natural sort if missing or corrupted.
    - Removes entries whose files no longer exist.
    - Appends newly added files at the end in natural sort order.
    """
    actual_files = _scan_image_files(work_dir)
    meta_path = work_dir / META_FILENAME

    existing_meta: dict[str, Any] | None = None
    needs_write = False

    if meta_path.is_file():
        try:
            with meta_path.open("r", encoding="utf-8") as fp:
                loaded = json.load(fp)
            if isinstance(loaded, dict):
                existing_meta = loaded
            else:
                needs_write = True
        except (OSError, json.JSONDecodeError):
            needs_write = True
    else:
        needs_write = True

    raw_title = existing_meta.get("title") if existing_meta else None
    if isinstance(raw_title, str) and raw_title.strip():
        title = raw_title.strip()
    else:
        title = work_dir.name
        needs_write = True

    raw_order = existing_meta.get("order") if existing_meta else None
    synced_order: list[str] = []
    seen: set[str] = set()

    if isinstance(raw_order, list):
        for item in raw_order:
            if isinstance(item, str) and item in actual_files and item not in seen:
                synced_order.append(item)
                seen.add(item)
    else:
        needs_write = True

    missing_from_meta = sorted(actual_files - seen, key=natural_sort_key)
    synced_order.extend(missing_from_meta)

    if existing_meta is None or existing_meta.get("order") != synced_order or existing_meta.get("title") != title:
        needs_write = True

    meta_data = {"title": title, "order": synced_order}
    if needs_write:
        _write_meta_atomic(work_dir, meta_data)

    return meta_data


def build_image_url(work_id: str, filename: str) -> str:
    """Build URL path for an image resource."""
    return f"/images/{quote(work_id, safe='')}/{quote(filename, safe='')}"


def list_works(works_dir: Path) -> list[dict[str, Any]]:
    """Return metadata summaries for all works in works_dir."""
    root = works_dir.resolve()
    if not root.is_dir():
        return []

    work_dirs: list[Path] = []
    for entry in root.iterdir():
        if entry.name.startswith("."):
            continue
        if not entry.is_dir():
            continue
        resolved = entry.resolve()
        if resolved.is_relative_to(root) and resolved.parent == root:
            work_dirs.append(resolved)

    work_dirs.sort(key=lambda p: natural_sort_key(p.name))

    results: list[dict[str, Any]] = []
    for work_dir in work_dirs:
        meta = sync_work_meta(work_dir)
        order: list[str] = meta["order"]
        thumbnail = build_image_url(work_dir.name, order[0]) if order else None
        results.append(
            {
                "id": work_dir.name,
                "title": meta["title"],
                "count": len(order),
                "thumbnail": thumbnail,
            }
        )
    return results


def get_work_detail(works_dir: Path, work_id: str) -> dict[str, Any]:
    """Return synced metadata and sorted image list for a single work."""
    work_dir = resolve_work_dir(works_dir, work_id)
    meta = sync_work_meta(work_dir)
    order: list[str] = meta["order"]
    return {
        "id": work_dir.name,
        "title": meta["title"],
        "count": len(order),
        "images": [
            {"filename": name, "url": build_image_url(work_dir.name, name)}
            for name in order
        ],
    }


def update_work_order(
    works_dir: Path,
    work_id: str,
    new_order: list[str],
    title: str | None = None,
) -> dict[str, Any]:
    """Persist an updated image order (and optional title) into meta.json."""
    work_dir = resolve_work_dir(works_dir, work_id)
    current_meta = sync_work_meta(work_dir)
    actual_files = _scan_image_files(work_dir)

    cleaned_order: list[str] = []
    seen: set[str] = set()
    for name in new_order:
        validate_path_segment(name, "filename")
        if name not in actual_files:
            raise HTTPException(
                status_code=400,
                detail=f"Image '{name}' does not exist in work '{work_id}'.",
            )
        if name not in seen:
            cleaned_order.append(name)
            seen.add(name)

    # Preserve any files on disk not present in request payload (e.g. concurrent additions)
    remaining = sorted(actual_files - seen, key=natural_sort_key)
    cleaned_order.extend(remaining)

    updated_title = current_meta["title"]
    if title is not None:
        stripped = title.strip()
        if stripped:
            updated_title = stripped

    _write_meta_atomic(work_dir, {"title": updated_title, "order": cleaned_order})
    return get_work_detail(works_dir, work_id)


def _sanitize_upload_filename(original_name: str | None) -> str:
    """Sanitize uploaded filename and validate extension."""
    if not original_name:
        raise HTTPException(status_code=400, detail="Uploaded file must have a filename.")

    basename = Path(original_name).name
    cleaned = _UNSAFE_FILENAME_RE.sub("_", basename).strip(" .")
    if not cleaned:
        raise HTTPException(status_code=400, detail="Invalid filename.")

    suffix = Path(cleaned).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        allowed_list = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file extension '{suffix}'. Allowed: {allowed_list}",
        )

    stem = Path(cleaned).stem.strip(" .")
    if not stem:
        stem = "image"

    return f"{stem}{suffix}"


def _unique_filename(work_dir: Path, desired_name: str) -> str:
    """Generate a non-colliding filename in work_dir."""
    candidate = desired_name
    stem = Path(desired_name).stem
    suffix = Path(desired_name).suffix
    counter = 1
    while (work_dir / candidate).exists():
        candidate = f"{stem}_{counter}{suffix}"
        counter += 1
    return candidate


async def save_uploaded_images(
    works_dir: Path,
    work_id: str,
    files: list[UploadFile],
    max_size_bytes: int,
) -> dict[str, Any]:
    """Validate and save uploaded images into work_dir and append to meta.json."""
    work_dir = resolve_work_dir(works_dir, work_id)
    if not files:
        raise HTTPException(status_code=400, detail="No files provided.")

    meta = sync_work_meta(work_dir)
    added_filenames: list[str] = []

    for upload in files:
        safe_name = _sanitize_upload_filename(upload.filename)
        content = await upload.read(max_size_bytes + 1)
        if not content:
            raise HTTPException(
                status_code=400,
                detail=f"File '{upload.filename}' is empty.",
            )
        if len(content) > max_size_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"File '{upload.filename}' exceeds maximum allowed size.",
            )

        # Verify that the uploaded payload is a valid image
        try:
            with Image.open(io.BytesIO(content)) as img:
                img.verify()
        except (UnidentifiedImageError, OSError) as exc:
            raise HTTPException(
                status_code=400,
                detail=f"File '{upload.filename}' is not a valid image.",
            ) from exc

        final_name = _unique_filename(work_dir, safe_name)
        target_path = (work_dir / final_name).resolve()
        if not target_path.is_relative_to(work_dir) or target_path.parent != work_dir:
            raise HTTPException(status_code=403, detail="Access denied.")

        with target_path.open("wb") as fp:
            fp.write(content)

        meta["order"].append(final_name)
        added_filenames.append(final_name)

    _write_meta_atomic(work_dir, meta)
    detail = get_work_detail(works_dir, work_id)
    return {
        "added": [
            {"filename": name, "url": build_image_url(work_dir.name, name)}
            for name in added_filenames
        ],
        "work": detail,
    }

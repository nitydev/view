"""Validation and storage of uploaded images."""

from __future__ import annotations

import io
import os
import re
from pathlib import Path
from typing import Any

from fastapi import UploadFile
from fastapi.concurrency import run_in_threadpool
from PIL import Image, UnidentifiedImageError

from app.errors import InvalidRequestError, PayloadTooLargeError
from app.metadata import WorkMeta, sync_work_meta, work_lock, write_meta
from app.paths import (
    ALLOWED_EXTENSIONS,
    ALLOWED_IMAGE_FORMATS,
    has_image_extension,
    resolve_child,
    resolve_work_dir,
)
from app.works import build_work_detail, image_entries

_UNSAFE_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_PATH_SEPARATOR_RE = re.compile(r"[/\\]")
MAX_FILENAME_STEM_LENGTH = 100


def _sanitize_filename(original_name: str | None) -> str:
    """Sanitize uploaded filename and validate extension."""
    if not original_name:
        raise InvalidRequestError("Uploaded file must have a filename.")

    basename = _PATH_SEPARATOR_RE.split(original_name)[-1]
    cleaned = _UNSAFE_FILENAME_RE.sub("_", basename).strip(" .")
    if not cleaned:
        raise InvalidRequestError("Invalid filename.")

    suffix = Path(cleaned).suffix.lower()
    if not has_image_extension(cleaned):
        allowed_list = ", ".join(sorted(ALLOWED_EXTENSIONS))
        raise InvalidRequestError(
            f"Unsupported file extension '{suffix}'. Allowed: {allowed_list}"
        )

    stem = Path(cleaned).stem[:MAX_FILENAME_STEM_LENGTH].strip(" .") or "image"
    return f"{stem}{suffix}"


def _unique_filename(desired_name: str, reserved_lower: set[str]) -> str:
    """Generate a case-insensitively non-colliding filename."""
    desired = Path(desired_name)
    candidate = desired_name
    counter = 1
    while candidate.lower() in reserved_lower:
        candidate = f"{desired.stem}_{counter}{desired.suffix}"
        counter += 1
    reserved_lower.add(candidate.lower())
    return candidate


def _verify_image_bytes(content: bytes, display_name: str) -> None:
    """Verify that raw bytes decode as one of the allowed image formats."""
    try:
        with Image.open(io.BytesIO(content)) as img:
            img_format = img.format
            img.verify()
    except (UnidentifiedImageError, OSError) as exc:
        raise InvalidRequestError(
            f"File '{display_name}' is not a valid image."
        ) from exc

    if img_format not in ALLOWED_IMAGE_FORMATS:
        allowed_formats = ", ".join(sorted(ALLOWED_IMAGE_FORMATS))
        raise InvalidRequestError(
            f"File '{display_name}' has unsupported image format '{img_format}'. "
            f"Allowed: {allowed_formats}"
        )


def _write_file_exclusive(target: Path, content: bytes) -> None:
    """Create a new file exclusively and write content to it."""
    fd = os.open(str(target), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(content)
    except Exception:
        if target.exists():
            target.unlink()
        raise


def _commit_uploads(
    work_dir: Path, validated: list[tuple[str, bytes]]
) -> tuple[list[str], WorkMeta]:
    """Write all validated uploads and update meta.json atomically per work."""
    with work_lock(work_dir):
        meta = sync_work_meta(work_dir)
        reserved_lower = {entry.name.lower() for entry in work_dir.iterdir()}
        written_paths: list[Path] = []
        added: list[str] = []

        try:
            for safe_name, content in validated:
                final_name = _unique_filename(safe_name, reserved_lower)
                target = resolve_child(work_dir, final_name)
                _write_file_exclusive(target, content)
                written_paths.append(target)
                added.append(final_name)

            updated_meta: WorkMeta = {
                "title": meta["title"],
                "order": [*meta["order"], *added],
            }
            write_meta(work_dir, updated_meta)
        except Exception:
            for path in written_paths:
                try:
                    path.unlink()
                except OSError:
                    pass
            raise

        return added, updated_meta


async def _read_and_validate_upload(
    upload: UploadFile, max_size_bytes: int
) -> tuple[str, bytes]:
    """Sanitize name, read bytes within limit, and verify image content."""
    try:
        safe_name = _sanitize_filename(upload.filename)
        display_name = upload.filename or safe_name
        content = await upload.read(max_size_bytes + 1)
        if not content:
            raise InvalidRequestError(f"File '{display_name}' is empty.")
        if len(content) > max_size_bytes:
            raise PayloadTooLargeError(
                f"File '{display_name}' exceeds maximum allowed size."
            )
    finally:
        await upload.close()

    await run_in_threadpool(_verify_image_bytes, content, display_name)
    return safe_name, content


async def save_uploaded_images(
    works_dir: Path,
    work_id: str,
    files: list[UploadFile],
    max_size_bytes: int,
) -> dict[str, Any]:
    """Validate all uploaded images first, then save atomically and update meta.json."""
    work_dir = resolve_work_dir(works_dir, work_id)
    if not files:
        raise InvalidRequestError("No files provided.")

    validated = [
        await _read_and_validate_upload(upload, max_size_bytes) for upload in files
    ]
    added, updated_meta = await run_in_threadpool(_commit_uploads, work_dir, validated)
    return {
        "added": image_entries(work_dir.name, added),
        "work": build_work_detail(work_dir.name, updated_meta),
    }

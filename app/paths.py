"""Path safety, supported image types, and natural sorting."""

from __future__ import annotations

import re
from pathlib import Path

from app.errors import AccessDeniedError, InvalidRequestError, NotFoundError

ALLOWED_EXTENSIONS: frozenset[str] = frozenset(
    {".jpg", ".jpeg", ".png", ".webp", ".gif"}
)
ALLOWED_IMAGE_FORMATS: frozenset[str] = frozenset({"JPEG", "PNG", "WEBP", "GIF"})

_NATURAL_SPLIT_RE = re.compile(r"(\d+)")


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


def is_hidden(name: str) -> bool:
    return name.startswith(".")


def has_image_extension(name: str) -> bool:
    return Path(name).suffix.lower() in ALLOWED_EXTENSIONS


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
        raise InvalidRequestError(f"Invalid {label}.")
    return segment


def is_direct_child(parent: Path, entry: Path) -> bool:
    """Return True if entry resolves to a direct child of parent.

    parent must already be resolved.
    """
    try:
        return entry.resolve().parent == parent
    except OSError:
        return False


def resolve_child(parent: Path, name: str) -> Path:
    """Resolve parent/name, rejecting anything not directly inside parent.

    Symlinks are followed first, so links that lead elsewhere are rejected.
    """
    resolved_parent = parent.resolve()
    candidate = (resolved_parent / name).resolve()
    if candidate.parent != resolved_parent:
        raise AccessDeniedError()
    return candidate


def resolve_work_dir(works_dir: Path, work_id: str) -> Path:
    """Resolve and verify a work directory strictly inside works_dir."""
    validate_path_segment(work_id, "work_id")
    if is_hidden(work_id):
        raise NotFoundError("Work not found.")

    work_dir = resolve_child(works_dir.resolve(), work_id)
    if not work_dir.is_dir():
        raise NotFoundError("Work not found.")
    return work_dir


def resolve_image_path(works_dir: Path, work_id: str, filename: str) -> Path:
    """Resolve and verify an image file strictly inside the target work directory."""
    work_dir = resolve_work_dir(works_dir, work_id)
    validate_path_segment(filename, "filename")
    if is_hidden(filename) or not has_image_extension(filename):
        raise NotFoundError("Image not found.")

    image_path = resolve_child(work_dir, filename)
    if not image_path.is_file():
        raise NotFoundError("Image not found.")
    return image_path

"""Pydantic models for PictureView API requests and responses."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Response for the health check endpoint."""

    status: str


class ImageEntry(BaseModel):
    """API representation of a single image inside a work."""

    filename: str
    url: str


class WorkSummary(BaseModel):
    """Summary entry for a work in the works list."""

    id: str
    title: str
    count: int
    thumbnail: Optional[str] = None


class WorkListResponse(BaseModel):
    """Response listing all available works."""

    works: list[WorkSummary]


class WorkDetail(BaseModel):
    """Full metadata and ordered image list for a single work."""

    id: str
    title: str
    count: int
    images: list[ImageEntry]


class UpdateOrderRequest(BaseModel):
    """Payload for updating image display order and optional work title."""

    order: list[str] = Field(default_factory=list)
    title: Optional[str] = None


class UploadResponse(BaseModel):
    """Response returned after uploading images to a work."""

    added: list[ImageEntry]
    work: WorkDetail

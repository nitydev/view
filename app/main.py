"""FastAPI entry point for PictureView."""

from __future__ import annotations

from fastapi import FastAPI, File, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.config import Settings, load_settings
from app.middleware import IPAllowlistMiddleware
from app.storage import (
    get_work_detail,
    list_works,
    resolve_image_path,
    save_uploaded_images,
    update_work_order,
)


class UpdateOrderRequest(BaseModel):
    """Payload for updating image display order and optional work title."""

    order: list[str] = Field(default_factory=list)
    title: str | None = None


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""
    runtime_settings = settings or load_settings()

    fastapi_app = FastAPI(
        title="PictureView",
        description="DB-less local web image viewer API",
        version="0.1.0",
    )

    fastapi_app.add_middleware(
        IPAllowlistMiddleware,
        allowed_networks=runtime_settings.allowed_networks,
    )

    @fastapi_app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @fastapi_app.get("/api/works")
    def api_list_works() -> dict[str, list[dict]]:
        return {"works": list_works(runtime_settings.works_dir)}

    @fastapi_app.get("/api/works/{work_id}")
    def api_get_work(work_id: str) -> dict:
        return get_work_detail(runtime_settings.works_dir, work_id)

    @fastapi_app.put("/api/works/{work_id}/order")
    def api_update_order(work_id: str, body: UpdateOrderRequest) -> dict:
        return update_work_order(
            runtime_settings.works_dir,
            work_id,
            body.order,
            title=body.title,
        )

    @fastapi_app.post("/api/works/{work_id}/upload")
    async def api_upload_images(
        work_id: str,
        files: list[UploadFile] = File(...),
    ) -> dict:
        return await save_uploaded_images(
            runtime_settings.works_dir,
            work_id,
            files,
            max_size_bytes=runtime_settings.max_upload_size_bytes,
        )

    @fastapi_app.get("/images/{work_id}/{filename}")
    def api_get_image(work_id: str, filename: str) -> FileResponse:
        image_path = resolve_image_path(runtime_settings.works_dir, work_id, filename)
        return FileResponse(
            path=image_path,
            headers={"Cache-Control": "private, max-age=60"},
        )

    if runtime_settings.static_dir.is_dir():
        fastapi_app.mount(
            "/static",
            StaticFiles(directory=str(runtime_settings.static_dir)),
            name="static",
        )

    @fastapi_app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(runtime_settings.static_dir / "index.html")

    return fastapi_app


app = create_app()

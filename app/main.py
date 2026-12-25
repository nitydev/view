"""FastAPI entry point for PictureView."""

from __future__ import annotations

from fastapi import FastAPI, File, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import Settings, load_settings
from app.errors import PictureViewError
from app.middleware import IPAllowlistMiddleware
from app.paths import resolve_image_path
from app.schemas import (
    HealthResponse,
    UpdateOrderRequest,
    UploadResponse,
    WorkDetail,
    WorkListResponse,
)
from app.uploads import save_uploaded_images
from app.works import get_work_detail, list_works, update_work_order


async def handle_app_error(_request: Request, exc: PictureViewError) -> JSONResponse:
    """Report application errors in FastAPI's standard {"detail": ...} format."""
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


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
    fastapi_app.add_exception_handler(PictureViewError, handle_app_error)

    @fastapi_app.get("/api/health", response_model=HealthResponse)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @fastapi_app.get("/api/works", response_model=WorkListResponse)
    def api_list_works() -> dict[str, list[dict]]:
        return {"works": list_works(runtime_settings.works_dir)}

    @fastapi_app.get("/api/works/{work_id}", response_model=WorkDetail)
    def api_get_work(work_id: str) -> dict:
        return get_work_detail(runtime_settings.works_dir, work_id)

    @fastapi_app.put("/api/works/{work_id}/order", response_model=WorkDetail)
    def api_update_order(work_id: str, body: UpdateOrderRequest) -> dict:
        return update_work_order(
            runtime_settings.works_dir,
            work_id,
            body.order,
            title=body.title,
        )

    @fastapi_app.post("/api/works/{work_id}/upload", response_model=UploadResponse)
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

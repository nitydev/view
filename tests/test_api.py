"""Automated tests for PictureView backend API, storage sync, and security."""

from __future__ import annotations

import io
import json
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings, load_settings, parse_networks
from app.main import create_app


def _make_image_bytes(fmt: str = "PNG", color: tuple[int, int, int] = (40, 90, 160)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (64, 96), color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _create_sample_works(works_dir: Path) -> None:
    work_a = works_dir / "作品A"
    work_a.mkdir(parents=True)
    for name, fmt in [("10.jpg", "JPEG"), ("2.png", "PNG"), ("1.webp", "WEBP")]:
        (work_a / name).write_bytes(_make_image_bytes(fmt))

    work_b = works_dir / "work_b"
    work_b.mkdir(parents=True)
    for name in ("01.png", "02.png"):
        (work_b / name).write_bytes(_make_image_bytes("PNG"))


def _make_client(
    works_dir: Path,
    client_ip: str = "127.0.0.1",
    allowed_ips: tuple[str, ...] | None = None,
) -> TestClient:
    kwargs = {"works_dir": works_dir}
    if allowed_ips is not None:
        kwargs["allowed_networks"] = parse_networks(allowed_ips)
    app = create_app(Settings(**kwargs))
    return TestClient(app, client=(client_ip, 50000))


def test_list_works_natural_sort_and_meta_auto_sync(tmp_path: Path) -> None:
    works_dir = tmp_path / "works"
    _create_sample_works(works_dir)

    client = _make_client(works_dir)
    res = client.get("/api/works")
    assert res.status_code == 200
    works = res.json()["works"]
    assert len(works) == 2

    # Natural sort should produce 1.webp, 2.png, 10.jpg and auto-generate meta.json
    detail_res = client.get("/api/works/作品A")
    assert detail_res.status_code == 200
    detail = detail_res.json()
    assert [img["filename"] for img in detail["images"]] == ["1.webp", "2.png", "10.jpg"]

    meta_path = works_dir / "作品A" / "meta.json"
    assert meta_path.is_file()
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    assert meta["order"] == ["1.webp", "2.png", "10.jpg"]

    # Simulate direct filesystem changes: remove 2.png, add 3.jpg and 20.jpg
    (works_dir / "作品A" / "2.png").unlink()
    (works_dir / "作品A" / "20.jpg").write_bytes(_make_image_bytes("JPEG"))
    (works_dir / "作品A" / "3.jpg").write_bytes(_make_image_bytes("JPEG"))

    synced = client.get("/api/works/作品A").json()
    assert [img["filename"] for img in synced["images"]] == [
        "1.webp",
        "10.jpg",
        "3.jpg",
        "20.jpg",
    ]


def test_get_image_and_update_order(tmp_path: Path) -> None:
    works_dir = tmp_path / "works"
    _create_sample_works(works_dir)
    client = _make_client(works_dir)

    img_res = client.get("/images/work_b/01.png")
    assert img_res.status_code == 200
    assert img_res.headers["content-type"].startswith("image/png")

    update_res = client.put(
        "/api/works/work_b/order",
        json={"order": ["02.png", "01.png"], "title": "カスタムタイトル"},
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["title"] == "カスタムタイトル"
    assert [img["filename"] for img in updated["images"]] == ["02.png", "01.png"]

    # Confirm persisted in meta.json
    meta = json.loads((works_dir / "work_b" / "meta.json").read_text(encoding="utf-8"))
    assert meta["title"] == "カスタムタイトル"
    assert meta["order"] == ["02.png", "01.png"]


def test_upload_images_and_collision_handling(tmp_path: Path) -> None:
    works_dir = tmp_path / "works"
    _create_sample_works(works_dir)
    client = _make_client(works_dir)

    res = client.post(
        "/api/works/work_b/upload",
        files=[
            ("files", ("01.png", _make_image_bytes("PNG"), "image/png")),
            ("files", ("extra.jpg", _make_image_bytes("JPEG"), "image/jpeg")),
        ],
    )
    assert res.status_code == 200
    body = res.json()
    added_names = [item["filename"] for item in body["added"]]
    assert added_names == ["01_1.png", "extra.jpg"]
    assert [item["filename"] for item in body["work"]["images"]] == [
        "01.png",
        "02.png",
        "01_1.png",
        "extra.jpg",
    ]

    # Reject non-image disguised with .png extension
    bad_res = client.post(
        "/api/works/work_b/upload",
        files=[("files", ("fake.png", b"not an image", "image/png"))],
    )
    assert bad_res.status_code == 400


def test_path_traversal_protection(tmp_path: Path) -> None:
    works_dir = tmp_path / "works"
    _create_sample_works(works_dir)
    secret_file = tmp_path / "secret.png"
    secret_file.write_bytes(_make_image_bytes("PNG"))

    client = _make_client(works_dir)

    for bad_path in (
        "/images/work_b/..%2F..%2Fsecret.png",
        "/images/..%2F/secret.png",
        "/images/work_b/meta.json",
        "/api/works/..%2Fworks",
    ):
        res = client.get(bad_path)
        assert res.status_code in (400, 403, 404)


def test_ip_allowlist_default_and_custom(tmp_path: Path, monkeypatch) -> None:
    works_dir = tmp_path / "works"
    _create_sample_works(works_dir)

    # Default allows localhost and private RFC1918 networks + IPv4-mapped IPv6
    for allowed_ip in (
        "127.0.0.1",
        "::1",
        "192.168.1.42",
        "10.0.0.15",
        "172.16.10.5",
        "::ffff:192.168.1.99",
    ):
        client = _make_client(works_dir, client_ip=allowed_ip)
        assert client.get("/api/health").status_code == 200

    # Default blocks external/public IP addresses
    for blocked_ip in ("203.0.113.10", "8.8.8.8", "172.32.0.1", "testclient"):
        client = _make_client(works_dir, client_ip=blocked_ip)
        res = client.get("/api/works")
        assert res.status_code == 403

    # Custom ALLOWED_IPS via environment variable restricts to specific IPs only
    monkeypatch.setenv("ALLOWED_IPS", "127.0.0.1,192.168.1.50")
    monkeypatch.setenv("PICTUREVIEW_WORKS_DIR", str(works_dir))
    custom_settings = load_settings(config_path=tmp_path / "nonexistent.json")
    custom_app = create_app(custom_settings)

    allowed_client = TestClient(custom_app, client=("192.168.1.50", 50000))
    assert allowed_client.get("/api/works").status_code == 200

    denied_lan_client = TestClient(custom_app, client=("192.168.1.51", 50000))
    assert denied_lan_client.get("/api/works").status_code == 403

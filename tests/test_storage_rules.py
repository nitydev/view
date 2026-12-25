"""Tests for meta.json recovery, error responses, and configuration precedence."""

from __future__ import annotations

import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import BASE_DIR, Settings, load_settings, parse_networks
from app.main import create_app
from app.metadata import merge_order, scan_image_files, sync_work_meta
from app.works import update_work_order


def _image_bytes(fmt: str = "PNG") -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (8, 8)).save(buf, format=fmt)
    return buf.getvalue()


def _png() -> bytes:
    return _image_bytes("PNG")


@pytest.fixture
def work_dir(tmp_path: Path) -> Path:
    path = tmp_path.resolve() / "works" / "work"
    path.mkdir(parents=True)
    for name in ("1.png", "2.png", "10.png"):
        (path / name).write_bytes(_png())
    return path


@pytest.fixture
def client(work_dir: Path) -> TestClient:
    settings = Settings(works_dir=work_dir.parent, max_upload_size_bytes=2000)
    return TestClient(create_app(settings), client=("127.0.0.1", 50000))


def test_merge_order_drops_invalid_and_appends_in_natural_order() -> None:
    preferred = ["b.png", "gone.png", "b.png", None]
    assert merge_order(preferred, {"10.png", "2.png", "b.png"}) == [
        "b.png",
        "2.png",
        "10.png",
    ]


@pytest.mark.parametrize("content", ["{broken", "[1]", "{}", '{"title": 5, "order": "x"}'])
def test_unusable_meta_is_regenerated(work_dir: Path, content: str) -> None:
    meta_path = work_dir / "meta.json"
    meta_path.write_text(content, encoding="utf-8")

    expected = {"title": "work", "order": ["1.png", "2.png", "10.png"]}
    assert sync_work_meta(work_dir) == expected
    assert json.loads(meta_path.read_text(encoding="utf-8")) == expected


@pytest.mark.parametrize("encoding", ["utf-8", "utf-8-sig", "utf-16", "cp932"])
def test_meta_encodings_are_supported(
    client: TestClient, work_dir: Path, encoding: str
) -> None:
    content = '{"title": "作品タイトル", "order": ["10.png", "2.png", "1.png"]}'
    raw = content.encode(encoding)
    (work_dir / "meta.json").write_bytes(raw)

    detail = client.get("/api/works/work").json()
    assert detail["title"] == "作品タイトル"
    assert [img["filename"] for img in detail["images"]] == ["10.png", "2.png", "1.png"]
    assert (work_dir / "meta.json").read_bytes() == raw


def test_undecodable_meta_does_not_break_the_list(
    client: TestClient, work_dir: Path
) -> None:
    (work_dir / "meta.json").write_bytes(b'{"title": "\x85 "}')
    works = client.get("/api/works").json()["works"]
    assert [(work["title"], work["count"]) for work in works] == [("work", 3)]


def test_consistent_meta_is_not_rewritten(work_dir: Path) -> None:
    content = '{"title": "T", "order": ["10.png", "2.png", "1.png"], "memo": "keep"}'
    (work_dir / "meta.json").write_text(content, encoding="utf-8")

    sync_work_meta(work_dir)
    assert (work_dir / "meta.json").read_text(encoding="utf-8") == content


def test_symlinks_outside_works_are_not_served(
    client: TestClient, work_dir: Path, tmp_path: Path
) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.png").write_bytes(_png())
    (work_dir.parent / "linked").symlink_to(outside)
    (work_dir / "leak.png").symlink_to(outside / "secret.png")

    assert [work["id"] for work in client.get("/api/works").json()["works"]] == ["work"]
    assert client.get("/api/works/linked").status_code == 403
    assert client.get("/images/work/leak.png").status_code == 403


@pytest.mark.parametrize(
    ("filename", "content", "status", "detail"),
    [
        ("a.txt", b"x", 400, "Unsupported file extension '.txt'"),
        ("a.png", b"", 400, "is empty"),
        ("a.png", b"x" * 2001, 413, "exceeds maximum allowed size"),
        ("a.png", b"x", 400, "is not a valid image"),
    ],
)
def test_upload_errors(
    client: TestClient, filename: str, content: bytes, status: int, detail: str
) -> None:
    res = client.post(
        "/api/works/work/upload", files=[("files", (filename, content, "image/png"))]
    )
    assert res.status_code == status
    assert detail in res.json()["detail"]


def test_settings_precedence(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("PICTUREVIEW_WORKS_DIR", "ALLOWED_IPS", "EXTRA_ALLOWED_IPS", "MAX_UPLOAD_SIZE_MB"):
        monkeypatch.delenv(name, raising=False)
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "works_dir": "pictures",
                "allowed_ips": ["192.168.1.2"],
                "extra_allowed_ips": ["10.0.0.0/8"],
                "max_upload_size_mb": 3,
            }
        ),
        encoding="utf-8",
    )

    from_file = load_settings(config_path)
    assert from_file.works_dir == (BASE_DIR / "pictures").resolve()
    assert [str(n) for n in from_file.allowed_networks] == ["192.168.1.2/32", "10.0.0.0/8"]
    assert from_file.max_upload_size_bytes == 3 * 1024 * 1024

    monkeypatch.setenv("ALLOWED_IPS", "127.0.0.1")
    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "7")
    from_env = load_settings(config_path)
    assert [str(n) for n in from_env.allowed_networks] == ["127.0.0.1/32", "10.0.0.0/8"]
    assert from_env.max_upload_size_bytes == 7 * 1024 * 1024


def test_upload_batch_rolls_back_when_any_file_is_invalid(
    client: TestClient, work_dir: Path
) -> None:
    initial_meta = sync_work_meta(work_dir)
    initial_files = {p.name for p in work_dir.iterdir()}

    res = client.post(
        "/api/works/work/upload",
        files=[
            ("files", ("valid.png", _png(), "image/png")),
            ("files", ("broken.png", b"not an image", "image/png")),
        ],
    )
    assert res.status_code == 400
    assert "is not a valid image" in res.json()["detail"]
    assert {p.name for p in work_dir.iterdir()} == initial_files
    assert json.loads((work_dir / "meta.json").read_text(encoding="utf-8")) == initial_meta


def test_upload_rejects_disguised_non_allowed_image_format(client: TestClient) -> None:
    bmp_bytes = _image_bytes("BMP")
    res = client.post(
        "/api/works/work/upload",
        files=[("files", ("fake.png", bmp_bytes, "image/png"))],
    )
    assert res.status_code == 400
    assert "unsupported image format 'BMP'" in res.json()["detail"]


def test_upload_deduplicates_case_insensitive_names_in_same_batch(
    client: TestClient,
) -> None:
    res = client.post(
        "/api/works/work/upload",
        files=[
            ("files", ("dup.png", _png(), "image/png")),
            ("files", ("DUP.png", _png(), "image/png")),
        ],
    )
    assert res.status_code == 200
    assert [item["filename"] for item in res.json()["added"]] == ["dup.png", "DUP_1.png"]


def test_upload_sanitizes_windows_path_filename(client: TestClient) -> None:
    res = client.post(
        "/api/works/work/upload",
        files=[("files", (r"C:\Users\me\photo.png", _png(), "image/png"))],
    )
    assert res.status_code == 200
    assert [item["filename"] for item in res.json()["added"]] == ["photo.png"]


def test_scan_image_files_handles_unresolved_path_and_subdir_symlinks(
    client: TestClient, work_dir: Path, tmp_path: Path
) -> None:
    subdir = work_dir / "sub"
    subdir.mkdir()
    (subdir / "pic.png").write_bytes(_png())
    (work_dir / "nested_link.png").symlink_to(subdir / "pic.png")

    link_parent = tmp_path / "work_alias_parent"
    link_parent.symlink_to(work_dir.parent)
    unresolved_work_dir = link_parent / work_dir.name

    assert scan_image_files(unresolved_work_dir) == {"1.png", "2.png", "10.png"}
    assert client.get("/images/work/nested_link.png").status_code == 403


def test_sibling_symlink_work_is_not_duplicated(
    client: TestClient, work_dir: Path
) -> None:
    (work_dir.parent / "alias").symlink_to(work_dir)
    res = client.get("/api/works")
    assert res.status_code == 200
    assert [work["id"] for work in res.json()["works"]] == ["work"]


def test_config_validation_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("MAX_UPLOAD_SIZE_MB", raising=False)
    monkeypatch.delenv("ALLOWED_IPS", raising=False)

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid JSON in config file"):
        load_settings(bad_json)

    with pytest.raises(ValueError, match="Invalid IP or CIDR entry"):
        parse_networks(["not-an-ip"])

    bool_mb = tmp_path / "bool_mb.json"
    bool_mb.write_text(json.dumps({"max_upload_size_mb": True}), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid max_upload_size_mb value"):
        load_settings(bool_mb)

    monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "abc")
    with pytest.raises(ValueError, match="Invalid max_upload_size_mb value"):
        load_settings(tmp_path / "missing.json")


def test_concurrent_order_updates_and_sync_keep_valid_meta(work_dir: Path) -> None:
    works_dir = work_dir.parent
    orders = [
        ["1.png", "2.png", "10.png"],
        ["10.png", "1.png", "2.png"],
        ["2.png", "10.png", "1.png"],
    ]

    def worker(i: int) -> None:
        if i % 2 == 0:
            update_work_order(works_dir, "work", orders[i % len(orders)], title=f"T{i}")
        else:
            sync_work_meta(work_dir)

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(worker, range(40)))

    meta = json.loads((work_dir / "meta.json").read_text(encoding="utf-8"))
    assert set(meta["order"]) == {"1.png", "2.png", "10.png"}
    assert len(meta["order"]) == 3
    assert isinstance(meta["title"], str) and meta["title"]

"""Generate lightweight numbered dummy images for two sample works under ./works/."""

from __future__ import annotations

import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

BASE_DIR = Path(__file__).resolve().parent.parent
WORKS_DIR = BASE_DIR / "works"


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def create_numbered_image(
    output_path: Path,
    work_label: str,
    page_label: str,
    bg_color: tuple[int, int, int],
    accent_color: tuple[int, int, int],
) -> None:
    """Create a lightweight vertical test image with page number and label."""
    width, height = 720, 1080
    img = Image.new("RGB", (width, height), color=bg_color)
    draw = ImageDraw.Draw(img)

    # Decorative border frame
    margin = 36
    draw.rectangle(
        [margin, margin, width - margin, height - margin],
        outline=accent_color,
        width=6,
    )

    # Top bar band
    draw.rectangle([margin, margin, width - margin, margin + 110], fill=accent_color)

    title_font = _load_font(36)
    big_font = _load_font(160)
    sub_font = _load_font(32)

    draw.text(
        (width // 2, margin + 55),
        work_label,
        fill=(255, 255, 255),
        font=title_font,
        anchor="mm",
    )
    draw.text(
        (width // 2, height // 2 - 40),
        page_label,
        fill=(245, 247, 252),
        font=big_font,
        anchor="mm",
    )
    draw.text(
        (width // 2, height // 2 + 120),
        output_path.name,
        fill=(185, 195, 215),
        font=sub_font,
        anchor="mm",
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = output_path.suffix.lower()
    if suffix in (".jpg", ".jpeg"):
        img.save(output_path, format="JPEG", quality=82, optimize=True)
    elif suffix == ".webp":
        img.save(output_path, format="WEBP", quality=80)
    else:
        img.save(output_path, format="PNG", optimize=True)


def main() -> None:
    WORKS_DIR.mkdir(parents=True, exist_ok=True)

    # Sample Work 1: Includes mixed formats and natural-sort filenames + meta.json
    work_a = WORKS_DIR / "sample_work_a"
    work_a_files = [
        ("01.jpg", "01"),
        ("02.png", "02"),
        ("03.jpg", "03"),
        ("04.webp", "04"),
        ("10.jpg", "10"),
    ]
    palette_a = [
        ((24, 32, 52), (91, 140, 255)),
        ((28, 38, 60), (76, 166, 255)),
        ((22, 42, 56), (62, 184, 196)),
        ((30, 32, 58), (132, 118, 255)),
        ((26, 36, 50), (96, 178, 140)),
    ]
    for (filename, label), (bg, accent) in zip(work_a_files, palette_a):
        create_numbered_image(work_a / filename, "Sample Work A", f"#{label}", bg, accent)

    meta_a = {
        "title": "サンプル作品A（縦読みデモ）",
        "order": [name for name, _ in work_a_files],
    }
    (work_a / "meta.json").write_text(
        json.dumps(meta_a, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    # Sample Work 2: No initial meta.json to demonstrate natural sort & auto-generation
    work_b = WORKS_DIR / "sample_work_b"
    work_b_files = [
        ("1.jpg", "1"),
        ("2.jpg", "2"),
        ("3.png", "3"),
        ("10.jpg", "10"),
    ]
    palette_b = [
        ((46, 26, 38), (235, 107, 134)),
        ((52, 30, 34), (242, 132, 92)),
        ((42, 34, 48), (186, 116, 235)),
        ((34, 38, 46), (235, 176, 84)),
    ]
    for (filename, label), (bg, accent) in zip(work_b_files, palette_b):
        create_numbered_image(work_b / filename, "Sample Work B", f"P.{label}", bg, accent)

    meta_b_path = work_b / "meta.json"
    if meta_b_path.exists():
        meta_b_path.unlink()

    print(f"Created dummy works in {WORKS_DIR}")


if __name__ == "__main__":
    main()

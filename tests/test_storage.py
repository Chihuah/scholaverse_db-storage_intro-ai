import pytest
from pathlib import Path

from app.storage import (
    PNG_MAGIC,
    build_api_path,
    build_image_path,
    delete_file,
    resolve_safe_path,
    save_file,
    validate_png,
)


# === validate_png ===

def test_validate_png_valid():
    assert validate_png(PNG_MAGIC + b"\x00" * 100) is True


def test_validate_png_invalid_jpeg():
    jpeg_magic = b'\xff\xd8\xff\xe0' + b'\x00' * 100
    assert validate_png(jpeg_magic) is False


def test_validate_png_empty():
    assert validate_png(b"") is False


def test_validate_png_truncated():
    assert validate_png(PNG_MAGIC[:4]) is False


# === build_image_path ===

def test_build_image_path_full():
    path = build_image_path("411570001", 42, "full")
    assert path == "students/411570001/cards/card_042.png"


def test_build_image_path_thumbnail():
    path = build_image_path("411570001", 42, "thumbnail")
    assert path == "students/411570001/cards/card_042_thumb.png"


def test_build_image_path_zero_padded():
    path = build_image_path("411570001", 1, "full")
    assert path == "students/411570001/cards/card_001.png"


def test_build_api_path_full():
    path = build_api_path("411570001", 42, "full")
    assert path == "/students/411570001/cards/card_042.png"


def test_build_api_path_thumbnail():
    path = build_api_path("411570001", 42, "thumbnail")
    assert path == "/students/411570001/cards/card_042_thumb.png"


# === resolve_safe_path ===
# Note: temp_dirs autouse fixture already sets settings.image_root and creates the directory.

def test_resolve_safe_path_normal(tmp_path):
    result = resolve_safe_path("students/411570001/cards/card_001.png")
    assert result is not None
    assert str(result).startswith(str(tmp_path / "images"))


def test_resolve_safe_path_traversal(tmp_path):
    result = resolve_safe_path("../../../etc/passwd")
    assert result is None


def test_resolve_safe_path_double_dot_in_segment(tmp_path):
    result = resolve_safe_path("students/../../../etc/passwd")
    assert result is None


# === save_file ===

async def test_save_file(tmp_path):
    from app.config import settings
    content = PNG_MAGIC + b"\x00" * 100
    size = await save_file(content, "students/s001/cards/card_001.png")

    assert size == len(content)
    saved = (Path(settings.image_root) / "students/s001/cards/card_001.png").read_bytes()
    assert saved == content


def test_delete_file_success(tmp_path):
    from app.config import settings

    target = Path(settings.image_root) / "students/s001/cards/card_001.png"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(PNG_MAGIC + b"\x00" * 10)

    assert delete_file("/students/s001/cards/card_001.png") is True
    assert not target.exists()


def test_delete_file_unsafe_path(tmp_path):
    with pytest.raises(ValueError):
        delete_file("../../../etc/passwd")

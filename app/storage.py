from pathlib import Path
from app.config import settings

# PNG magic number (前 8 bytes)
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'


def _image_root() -> Path:
    """Dynamic lookup so tests can override settings.image_root at runtime."""
    return Path(settings.image_root)


def build_image_path(student_id: str, card_id: int, image_type: str) -> str:
    """組裝相對路徑（與 ai-worker 的 MockStorageUploader 邏輯一致）"""
    if image_type == "thumbnail":
        return f"students/{student_id}/cards/card_{card_id:03d}_thumb.png"
    return f"students/{student_id}/cards/card_{card_id:03d}.png"


def build_api_path(student_id: str, card_id: int, image_type: str) -> str:
    """組裝 API 回傳路徑（帶開頭 /）"""
    return "/" + build_image_path(student_id, card_id, image_type)


async def save_file(file_content: bytes, relative_path: str) -> int:
    """儲存檔案到磁碟，回傳 file_size (bytes)"""
    full_path = _image_root() / relative_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_bytes(file_content)
    return len(file_content)


def validate_png(content: bytes) -> bool:
    """檢查 PNG magic number"""
    return content[:8] == PNG_MAGIC


def resolve_safe_path(image_path: str) -> Path | None:
    """解析路徑並防止 path traversal，回傳安全的完整路徑或 None"""
    image_root = _image_root()
    full = (image_root / image_path).resolve()
    if not str(full).startswith(str(image_root.resolve())):
        return None
    return full


def delete_file(image_path: str) -> bool:
    """Delete one stored file by its API/relative path after safety checks."""
    normalized = image_path.lstrip("/")
    safe_path = resolve_safe_path(normalized)
    if safe_path is None:
        raise ValueError(f"Unsafe image path: {image_path}")
    if not safe_path.exists():
        return False
    safe_path.unlink()
    return True

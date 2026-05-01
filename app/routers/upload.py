import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.config import settings
from app.database import get_db
from app.schemas import UploadResponse
from app.storage import build_api_path, build_image_path, save_file, validate_png

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/api/images/upload", response_model=UploadResponse, status_code=201)
async def upload_image(
    file: UploadFile = File(...),
    student_id: str = Form(...),
    card_id: str = Form(...),
    image_type: str = Form(...),
    metadata: str | None = Form(None),
):
    # 讀取檔案內容
    content = await file.read()

    # 驗證 PNG magic number
    if not validate_png(content):
        raise HTTPException(status_code=400, detail="Invalid file format. Only PNG is accepted")

    # 驗證檔案大小
    max_bytes = settings.max_file_size_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"File too large. Max size: {settings.max_file_size_mb}MB",
        )

    # 轉換 card_id 為整數
    try:
        card_id_int = int(card_id)
    except ValueError:
        raise HTTPException(status_code=422, detail="card_id must be an integer")

    # 組裝路徑
    relative_path = build_image_path(student_id, card_id_int, image_type)
    api_path = build_api_path(student_id, card_id_int, image_type)

    # 儲存檔案
    try:
        file_size = await save_file(content, relative_path)
    except OSError as e:
        logger.error("Failed to save file %s: %s", relative_path, e)
        raise HTTPException(status_code=500, detail="Failed to save file")

    stored_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 寫入 DB
    db = await get_db()
    try:
        await db.execute(
            """
            INSERT OR REPLACE INTO images
                (card_id, student_id, image_type, image_path, file_size, mime_type, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, 'image/png', datetime('now'), datetime('now'))
            """,
            (card_id_int, student_id, image_type, api_path, file_size),
        )

        # 若有 metadata 且 image_type == "full"，寫入 generation_metadata
        if metadata and image_type == "full":
            try:
                meta = json.loads(metadata)
            except json.JSONDecodeError:
                logger.warning("Invalid metadata JSON, skipping metadata write")
                meta = {}

            if meta:
                await db.execute(
                    """
                    INSERT OR REPLACE INTO generation_metadata
                        (card_id, student_id, prompt, model_name, lora_used, seed, steps,
                         cfg_scale, width, height, generation_time_ms, generated_at,
                         backend_used, cloud_model, cloud_mode, cloud_quality,
                         fallback_from_cloud, cloud_error, reference_card_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                    """,
                    (
                        card_id_int,
                        student_id,
                        meta.get("prompt"),
                        meta.get("model_name"),
                        meta.get("lora_used"),
                        meta.get("seed"),
                        meta.get("steps"),
                        meta.get("cfg_scale"),
                        meta.get("width"),
                        meta.get("height"),
                        meta.get("generation_time_ms"),
                        meta.get("generated_at"),
                        meta.get("backend_used") or "local",
                        meta.get("cloud_model"),
                        meta.get("cloud_mode"),
                        meta.get("cloud_quality"),
                        1 if meta.get("fallback_from_cloud") else 0,
                        meta.get("cloud_error"),
                        meta.get("reference_card_id"),
                    ),
                )

        await db.commit()
    except Exception as e:
        logger.error("DB write failed for card_id=%s: %s", card_id_int, e)
        raise HTTPException(status_code=500, detail="Database write failed")
    finally:
        await db.close()

    return UploadResponse(image_path=api_path, file_size=file_size, stored_at=stored_at)

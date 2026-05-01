import logging

from fastapi import APIRouter, HTTPException

from app.database import get_db
from app.schemas import DimensionsInfo, ImageFile, MetadataResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/metadata/{card_id}", response_model=MetadataResponse)
async def get_metadata(card_id: int):
    db = await get_db()
    try:
        # 查詢 generation_metadata
        cursor = await db.execute(
            "SELECT * FROM generation_metadata WHERE card_id = ?",
            (card_id,),
        )
        meta_row = await cursor.fetchone()

        if meta_row is None:
            raise HTTPException(status_code=404, detail="Card not found")

        # 查詢 images（full + thumbnail）
        cursor = await db.execute(
            "SELECT image_type, image_path, file_size FROM images WHERE card_id = ?",
            (card_id,),
        )
        image_rows = await cursor.fetchall()
    finally:
        await db.close()

    images: dict[str, ImageFile] = {}
    for row in image_rows:
        images[row["image_type"]] = ImageFile(
            image_path=row["image_path"],
            file_size=row["file_size"],
        )

    dimensions = None
    if meta_row["width"] is not None or meta_row["height"] is not None:
        dimensions = DimensionsInfo(width=meta_row["width"], height=meta_row["height"])

    return MetadataResponse(
        card_id=meta_row["card_id"],
        student_id=meta_row["student_id"],
        prompt=meta_row["prompt"],
        model_name=meta_row["model_name"],
        lora_used=meta_row["lora_used"],
        seed=meta_row["seed"],
        steps=meta_row["steps"],
        cfg_scale=meta_row["cfg_scale"],
        dimensions=dimensions,
        generation_time_ms=meta_row["generation_time_ms"],
        generated_at=meta_row["generated_at"],
        backend_used=_safe_col(meta_row, "backend_used", default="local"),
        cloud_model=_safe_col(meta_row, "cloud_model"),
        cloud_mode=_safe_col(meta_row, "cloud_mode"),
        cloud_quality=_safe_col(meta_row, "cloud_quality"),
        fallback_from_cloud=bool(_safe_col(meta_row, "fallback_from_cloud", default=0)),
        cloud_error=_safe_col(meta_row, "cloud_error"),
        reference_card_id=_safe_col(meta_row, "reference_card_id"),
        images=images,
    )


def _safe_col(row, key: str, default=None):
    """Tolerate older rows without the cloud columns (defensive)."""
    try:
        value = row[key]
    except (IndexError, KeyError):
        return default
    return default if value is None else value

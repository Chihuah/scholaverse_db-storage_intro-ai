import logging

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.database import get_db
from app.storage import delete_file, resolve_safe_path

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/images/{image_path:path}")
async def get_image(image_path: str):
    # path traversal 防護
    if ".." in image_path:
        raise HTTPException(status_code=400, detail="Invalid path")

    safe_path = resolve_safe_path(image_path)
    if safe_path is None:
        raise HTTPException(status_code=400, detail="Invalid path")

    if not safe_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    return FileResponse(str(safe_path), media_type="image/png")


@router.delete("/api/images/card/{card_id}")
async def delete_card_assets(card_id: int):
    """Delete only the files and metadata explicitly recorded for one card_id."""
    db = await get_db()
    try:
        async with db.execute(
            "SELECT image_path FROM images WHERE card_id = ? ORDER BY image_type",
            (card_id,),
        ) as cursor:
            image_rows = await cursor.fetchall()

        async with db.execute(
            "SELECT COUNT(*) FROM generation_metadata WHERE card_id = ?",
            (card_id,),
        ) as cursor:
            metadata_count_row = await cursor.fetchone()

        metadata_rows = int(metadata_count_row[0]) if metadata_count_row else 0
        if not image_rows and metadata_rows == 0:
            raise HTTPException(status_code=404, detail="Card assets not found")

        image_paths = [row["image_path"] for row in image_rows]

        # Validate every stored path first so we never start deleting with an unsafe row.
        for image_path in image_paths:
            if resolve_safe_path(image_path.lstrip("/")) is None:
                logger.error(
                    "Unsafe stored image path for card_id=%s: %s",
                    card_id,
                    image_path,
                )
                raise HTTPException(status_code=500, detail="Unsafe stored image path")

        deleted_files = 0
        for image_path in image_paths:
            if delete_file(image_path):
                deleted_files += 1

        await db.execute("DELETE FROM images WHERE card_id = ?", (card_id,))
        await db.execute("DELETE FROM generation_metadata WHERE card_id = ?", (card_id,))
        await db.commit()

        return {
            "card_id": card_id,
            "deleted_files": deleted_files,
            "deleted_image_rows": len(image_rows),
            "deleted_metadata_rows": metadata_rows,
        }
    except HTTPException:
        await db.rollback()
        raise
    except ValueError as exc:
        await db.rollback()
        logger.error("Refused to delete unsafe path for card_id=%s: %s", card_id, exc)
        raise HTTPException(status_code=500, detail="Unsafe stored image path") from exc
    except Exception as exc:
        await db.rollback()
        logger.exception("Failed to delete card assets for card_id=%s", card_id)
        raise HTTPException(status_code=500, detail="Failed to delete card assets") from exc
    finally:
        await db.close()

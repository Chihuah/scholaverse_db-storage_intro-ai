import logging

from fastapi import APIRouter, HTTPException, Query

from app.database import get_db
from app.schemas import CardImageInfo, ImageListResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/images/list", response_model=ImageListResponse)
async def list_images(student_id: str = Query(...)):
    db = await get_db()
    try:
        cursor = await db.execute(
            """
            SELECT f.card_id, f.image_path, t.image_path AS thumbnail_path,
                   f.file_size, f.created_at
            FROM images f
            LEFT JOIN images t ON f.card_id = t.card_id AND t.image_type = 'thumbnail'
            WHERE f.student_id = ? AND f.image_type = 'full'
            ORDER BY f.card_id
            """,
            (student_id,),
        )
        rows = await cursor.fetchall()
    finally:
        await db.close()

    cards = [
        CardImageInfo(
            card_id=row["card_id"],
            image_path=row["image_path"],
            thumbnail_path=row["thumbnail_path"],
            file_size=row["file_size"],
            created_at=row["created_at"],
        )
        for row in rows
    ]

    return ImageListResponse(student_id=student_id, count=len(cards), cards=cards)

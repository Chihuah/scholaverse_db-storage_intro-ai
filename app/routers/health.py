import logging
import shutil

from fastapi import APIRouter

from app.config import settings
from app.database import get_db
from app.schemas import DiskUsage, HealthResponse

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/api/health", response_model=HealthResponse)
async def health_check():
    # 磁碟使用量
    try:
        usage = shutil.disk_usage(settings.image_root)
        disk = DiskUsage(
            total_gb=round(usage.total / 1024**3, 2),
            used_gb=round(usage.used / 1024**3, 2),
            free_gb=round(usage.free / 1024**3, 2),
            usage_percent=round(usage.used / usage.total * 100, 2),
        )
    except Exception:
        disk = DiskUsage(total_gb=0, used_gb=0, free_gb=0, usage_percent=0)

    # DB 查詢
    db_connected = False
    total_images = 0
    total_students = 0
    try:
        db = await get_db()
        try:
            cursor = await db.execute("SELECT COUNT(*) FROM images")
            row = await cursor.fetchone()
            total_images = row[0] if row else 0

            cursor = await db.execute("SELECT COUNT(DISTINCT student_id) FROM images")
            row = await cursor.fetchone()
            total_students = row[0] if row else 0

            db_connected = True
        finally:
            await db.close()
    except Exception as e:
        logger.error("Health check DB error: %s", e)

    return HealthResponse(
        status="ok",
        disk_usage=disk,
        db_connected=db_connected,
        total_images=total_images,
        total_students=total_students,
    )

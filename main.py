"""FastAPI app 入口 — Scholaverse DB Storage"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.routers import health, images, list_images, metadata, upload
from app.security import IPWhitelistMiddleware


logging.basicConfig(
    level=logging.DEBUG if settings.app_debug else logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting DB Storage service...")
    await init_db()
    logger.info("Database initialized at %s", settings.db_path)
    yield
    logger.info("DB Storage shutdown complete")


app = FastAPI(
    title="Scholaverse DB Storage",
    description="圖片儲存與 Metadata 服務",
    version="0.1.0",
    lifespan=lifespan,
)

# Middleware
app.add_middleware(IPWhitelistMiddleware)

# Routers
app.include_router(upload.router)
app.include_router(list_images.router)  # list_images must be before images (more specific path)
app.include_router(images.router)
app.include_router(metadata.router)
app.include_router(health.router)


@app.get("/")
async def root():
    return {
        "service": "Scholaverse DB Storage",
        "version": "0.1.0",
        "docs": "/docs",
    }

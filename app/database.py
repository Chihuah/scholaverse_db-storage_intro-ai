import aiosqlite
from app.config import settings

DB_INIT_SQL = """
CREATE TABLE IF NOT EXISTS images (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id         INTEGER NOT NULL,
    student_id      TEXT    NOT NULL,
    image_type      TEXT    NOT NULL CHECK(image_type IN ('full', 'thumbnail')),
    image_path      TEXT    NOT NULL UNIQUE,
    file_size       INTEGER NOT NULL,
    mime_type       TEXT    NOT NULL DEFAULT 'image/png',
    created_at      TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at      TEXT    NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_images_student_id ON images(student_id);
CREATE INDEX IF NOT EXISTS idx_images_card_id ON images(card_id);
CREATE UNIQUE INDEX IF NOT EXISTS idx_images_card_type ON images(card_id, image_type);

CREATE TABLE IF NOT EXISTS generation_metadata (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    card_id         INTEGER NOT NULL UNIQUE,
    student_id      TEXT    NOT NULL,
    prompt          TEXT,
    model_name      TEXT,
    lora_used       TEXT,
    seed            INTEGER,
    steps           INTEGER,
    cfg_scale       REAL,
    width           INTEGER,
    height          INTEGER,
    generation_time_ms  INTEGER,
    generated_at    TEXT,
    created_at      TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_metadata_card_id ON generation_metadata(card_id);
CREATE INDEX IF NOT EXISTS idx_metadata_student_id ON generation_metadata(student_id);
"""


async def get_db() -> aiosqlite.Connection:
    db = await aiosqlite.connect(settings.db_path)
    db.row_factory = aiosqlite.Row
    await db.execute("PRAGMA journal_mode=WAL")
    await db.execute("PRAGMA foreign_keys=ON")
    return db


async def init_db():
    db = await get_db()
    await db.executescript(DB_INIT_SQL)
    await db.close()

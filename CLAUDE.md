# vm-db-storage 開發規格書

> **版本**: 1.0
> **最後更新**: 2026-02-24
> **目標機器**: vm-db-storage (192.168.60.112)
> **角色**: Scholaverse 學習歷程卡牌平台 — 圖片儲存與 Metadata 服務

---

## 1. 專案概述

### 1.1 定位

vm-db-storage 是三台 VM 架構中的「**檔案儲存 + Metadata 資料庫**」，職責單純：

- **寫入**：接收 vm-ai-worker 上傳的卡牌圖片（原圖 + 縮圖），存入磁碟並記錄 metadata
- **讀取**：提供 vm-web-server 讀取圖片檔案、查詢學生卡牌列表、取得 metadata

本身不做任何 AI 運算，不對外網開放，僅接受內網兩台 VM 存取。

### 1.2 架構位置

```
使用者 → Cloudflare Tunnel → vm-web-server (192.168.60.111)
                                    │
                    ┌───────────────┤
                    │ POST /api/generate
                    ▼
              vm-ai-worker (192.168.60.110)
                    │
                    │ POST /api/images/upload (完成圖 + 縮圖)
                    ▼
              vm-db-storage (192.168.60.112)  ← 本專案
                    ▲
                    │ GET /api/images/...  (圖片 / 列表 / metadata)
                    │
              vm-web-server (192.168.60.111)
```

### 1.3 資料流

```
[ai-worker 生圖完成]
  → POST /api/images/upload  (multipart: file + student_id + card_id + image_type + metadata)
  → db-storage 存檔 + 寫 DB metadata
  → 回傳 { image_path, file_size, stored_at }

[web-server 需要顯示卡牌]
  → GET /api/images/students/{student_id}/cards/card_001.png   → 回傳圖片 binary
  → GET /api/images/list?student_id=411570001                  → 回傳該學生所有卡牌列表
  → GET /api/metadata/{card_id}                                → 回傳該卡牌生成 metadata
```

---

## 2. 技術棧

| 類別 | 選擇 | 理由 |
|------|------|------|
| **語言** | Python 3.12+ | 與 ai-worker 一致，降低維護成本 |
| **框架** | FastAPI + uvicorn | 與 ai-worker 一致，非同步 I/O 適合檔案操作 |
| **資料庫** | SQLite（aiosqlite） | 併發量低（僅兩台 VM 內網存取），免部署免維護，未來可無痛遷移 PostgreSQL |
| **ORM** | 不使用，直接 SQL | 表結構簡單，2 張表即可 |
| **檔案儲存** | 本機磁碟 `/data/images/` | 直接目錄結構，效能最佳 |
| **HTTP 客戶端** | 無需（本服務為被動接收） | — |
| **圖片驗證** | Pillow（僅驗證格式，不做處理） | 防止非 PNG 檔案上傳 |
| **測試** | pytest + pytest-asyncio + httpx | 與 ai-worker 測試方式一致 |

### 2.1 為什麼選 SQLite 而非 PostgreSQL

- vm-db-storage 的寫入源只有 ai-worker（GPU 一次只處理一張圖，寫入是序列化的）
- 讀取源只有 vm-web-server（學生查看自己的卡牌）
- 預估併發：寫入 < 1 req/min，讀取 < 10 req/sec
- SQLite 在 WAL 模式下可同時讀寫，完全足夠
- 未來若併發需求增長，只需改 config + 換 asyncpg 即可

---

## 3. 專案目錄結構

```
db-storage/                             # /home/<user>/db-storage
├── main.py                             # FastAPI app 入口
├── requirements.txt
├── .env                                # 環境變數（不入版控）
├── .env.example
├── CLAUDE.md                           # AI 開發指引
├── app/
│   ├── __init__.py
│   ├── config.py                       # 設定管理（讀取 .env）
│   ├── database.py                     # SQLite 連線管理 + 初始化
│   ├── schemas.py                      # Pydantic request/response 模型
│   ├── storage.py                      # 檔案系統操作（存檔 / 讀檔 / 刪檔）
│   └── routers/
│       ├── __init__.py
│       ├── upload.py                   # POST /api/images/upload
│       ├── images.py                   # GET /api/images/{path}
│       ├── list_images.py              # GET /api/images/list
│       ├── metadata.py                 # GET /api/metadata/{card_id}
│       └── health.py                   # GET /api/health
├── data/                               # 圖片儲存根目錄（不入版控）
│   └── images/
│       └── students/
│           └── {student_id}/
│               └── cards/
│                   ├── card_001.png
│                   └── card_001_thumb.png
├── tests/
│   ├── __init__.py
│   ├── conftest.py
│   ├── test_upload.py
│   ├── test_images.py
│   ├── test_list_images.py
│   ├── test_metadata.py
│   └── test_storage.py
└── scripts/
    └── test_upload.py                  # 手動測試腳本
```

---

## 4. 環境設定

### 4.1 環境變數 (.env.example)

```env
# === 應用設定 ===
APP_ENV=development
APP_DEBUG=true
APP_HOST=0.0.0.0
APP_PORT=8000

# === 儲存設定 ===
IMAGE_ROOT=/data/images
DB_PATH=/data/db-storage.sqlite3

# === 安全設定（允許存取的來源 IP）===
ALLOWED_UPLOAD_IPS=192.168.60.110
ALLOWED_READ_IPS=192.168.60.111,192.168.60.110

# === 檔案限制 ===
MAX_FILE_SIZE_MB=50
ALLOWED_EXTENSIONS=.png

# === 備份 ===
BACKUP_DIR=/data/backups
```

### 4.2 config.py 設計

```python
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    app_env: str = "development"
    app_debug: bool = True
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # 儲存
    image_root: str = "/data/images"
    db_path: str = "/data/db-storage.sqlite3"

    # 安全
    allowed_upload_ips: str = "192.168.60.110"          # ai-worker
    allowed_read_ips: str = "192.168.60.111,192.168.60.110"  # web-server + ai-worker

    # 限制
    max_file_size_mb: int = 50
    allowed_extensions: str = ".png"

    # 備份
    backup_dir: str = "/data/backups"

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}

settings = Settings()
```

---

## 5. 資料庫設計

### 5.1 SQLite 初始化 (database.py)

```python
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
```

### 5.2 ER 圖

```
┌─────────────────────────┐       ┌──────────────────────────────┐
│        images            │       │    generation_metadata        │
├─────────────────────────┤       ├──────────────────────────────┤
│ id          INTEGER PK   │       │ id              INTEGER PK   │
│ card_id     INTEGER      │──1:1──│ card_id         INTEGER UQ   │
│ student_id  TEXT         │       │ student_id      TEXT         │
│ image_type  TEXT         │       │ prompt          TEXT         │
│ image_path  TEXT UQ      │       │ model_name      TEXT         │
│ file_size   INTEGER      │       │ lora_used       TEXT         │
│ mime_type   TEXT         │       │ seed            INTEGER      │
│ created_at  TEXT         │       │ steps           INTEGER      │
│ updated_at  TEXT         │       │ cfg_scale       REAL         │
└─────────────────────────┘       │ width           INTEGER      │
                                   │ height          INTEGER      │
                                   │ generation_time_ms INTEGER   │
                                   │ generated_at    TEXT         │
                                   │ created_at      TEXT         │
                                   └──────────────────────────────┘
```

**關係**：一個 `card_id` 對應 2 筆 images（full + thumbnail）+ 1 筆 generation_metadata。

---

## 6. API 端點規格

### 6.1 總覽

| 方法 | 路徑 | 來源 | 說明 | 回應碼 |
|------|------|------|------|--------|
| POST | `/api/images/upload` | ai-worker | 上傳圖片 | 201 |
| GET | `/api/images/{image_path:path}` | web-server | 讀取圖片檔案 | 200 |
| GET | `/api/images/list` | web-server | 列出學生所有卡牌 | 200 |
| GET | `/api/metadata/{card_id}` | web-server | 取得卡牌 metadata | 200 |
| GET | `/api/health` | 任何 | 健康檢查 | 200 |

---

### 6.2 POST /api/images/upload

**呼叫方**: vm-ai-worker (192.168.60.110)

**Content-Type**: `multipart/form-data`

**Request Fields**:

| 欄位 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `file` | binary | ✅ | PNG 圖片檔案 |
| `student_id` | string | ✅ | 學生學號（如 `"411570001"`） |
| `card_id` | string | ✅ | 卡牌 ID（如 `"42"`，傳來時為字串） |
| `image_type` | string | ✅ | `"full"` 或 `"thumbnail"` |
| `metadata` | string (JSON) | ❌ | 生成相關資訊（見下方格式） |

**metadata JSON 格式（選填）**:
```json
{
  "prompt": "A noble elf mage standing in an ancient forest...",
  "model_name": "Z-Image-Turbo",
  "lora_used": "<lora:moode_fantasy_Impressions:0.5>",
  "seed": -1,
  "steps": 10,
  "cfg_scale": 1.0,
  "width": 880,
  "height": 1280,
  "generation_time_ms": 45000,
  "generated_at": "2026-02-24T10:00:00+00:00"
}
```

> **注意**：目前 ai-worker 的 `RealStorageUploader` 尚未傳送 metadata 欄位。upload endpoint 須將 metadata 視為選填，收到時寫入 `generation_metadata` 表，未收到時跳過即可。未來 ai-worker 會加上此欄位。

**處理流程**:
1. 驗證來源 IP 在 `ALLOWED_UPLOAD_IPS` 內
2. 驗證檔案為有效 PNG（讀取前 8 bytes 檢查 PNG magic number：`\x89PNG\r\n\x1a\n`）
3. 驗證檔案大小 ≤ `MAX_FILE_SIZE_MB`
4. 組裝目標路徑：`{IMAGE_ROOT}/students/{student_id}/cards/card_{card_id:03d}[_thumb].png`
5. 建立目錄（若不存在）+ 寫入檔案
6. 寫入 `images` 表（若同一 `card_id + image_type` 已存在，則覆蓋檔案 + UPDATE 記錄）
7. 若有 metadata 且 `image_type == "full"`，寫入/更新 `generation_metadata` 表
8. 回傳結果

**Response (201 Created)**:
```json
{
  "image_path": "/students/411570001/cards/card_042.png",
  "file_size": 524288,
  "stored_at": "2026-02-24T10:00:00Z"
}
```

**錯誤回應**:

| 狀況 | HTTP Code | Response |
|------|-----------|----------|
| 非允許 IP | 403 | `{"detail": "Access denied"}` |
| 非 PNG 檔案 | 400 | `{"detail": "Invalid file format. Only PNG is accepted"}` |
| 檔案過大 | 413 | `{"detail": "File too large. Max size: 50MB"}` |
| 缺少必填欄位 | 422 | FastAPI 自動驗證 |

---

### 6.3 GET /api/images/{image_path:path}

**呼叫方**: vm-web-server (192.168.60.111)

**路徑範例**:
- `GET /api/images/students/411570001/cards/card_042.png` → 原圖
- `GET /api/images/students/411570001/cards/card_042_thumb.png` → 縮圖

**處理流程**:
1. 驗證來源 IP
2. 組裝完整路徑：`{IMAGE_ROOT}/{image_path}`
3. 安全性檢查：確保路徑在 `IMAGE_ROOT` 內（防 path traversal `../../`）
4. 檢查檔案存在
5. 回傳 `FileResponse`

**Response (200)**:
- Content-Type: `image/png`
- Body: 圖片 binary

**錯誤回應**:

| 狀況 | HTTP Code | Response |
|------|-----------|----------|
| 非允許 IP | 403 | `{"detail": "Access denied"}` |
| 路徑包含 `..` | 400 | `{"detail": "Invalid path"}` |
| 檔案不存在 | 404 | `{"detail": "Image not found"}` |

---

### 6.4 GET /api/images/list

**呼叫方**: vm-web-server (192.168.60.111)

**Query Parameters**:

| 參數 | 類型 | 必填 | 說明 |
|------|------|------|------|
| `student_id` | string | ✅ | 學生學號 |

**Response (200)**:
```json
{
  "student_id": "411570001",
  "count": 3,
  "cards": [
    {
      "card_id": 1,
      "image_path": "/students/411570001/cards/card_001.png",
      "thumbnail_path": "/students/411570001/cards/card_001_thumb.png",
      "file_size": 524288,
      "created_at": "2026-02-20T10:00:00Z"
    },
    {
      "card_id": 2,
      "image_path": "/students/411570001/cards/card_002.png",
      "thumbnail_path": "/students/411570001/cards/card_002_thumb.png",
      "file_size": 612345,
      "created_at": "2026-02-22T14:30:00Z"
    }
  ]
}
```

> **實作提示**：查詢 `images` 表中 `student_id` 符合且 `image_type = 'full'` 的記錄，再 LEFT JOIN 同一 `card_id` 的 thumbnail 記錄組裝回應。

---

### 6.5 GET /api/metadata/{card_id}

**呼叫方**: vm-web-server (192.168.60.111)

**Response (200)**:
```json
{
  "card_id": 42,
  "student_id": "411570001",
  "prompt": "A noble elf mage standing in an ancient forest...",
  "model_name": "Z-Image-Turbo",
  "lora_used": "<lora:moode_fantasy_Impressions:0.5>",
  "seed": -1,
  "steps": 10,
  "cfg_scale": 1.0,
  "dimensions": {
    "width": 880,
    "height": 1280
  },
  "generation_time_ms": 45000,
  "generated_at": "2026-02-24T10:00:00Z",
  "images": {
    "full": {
      "image_path": "/students/411570001/cards/card_042.png",
      "file_size": 524288
    },
    "thumbnail": {
      "image_path": "/students/411570001/cards/card_042_thumb.png",
      "file_size": 32768
    }
  }
}
```

**錯誤回應**:

| 狀況 | HTTP Code | Response |
|------|-----------|----------|
| card_id 不存在 | 404 | `{"detail": "Card not found"}` |

---

### 6.6 GET /api/health

**Response (200)**:
```json
{
  "status": "ok",
  "disk_usage": {
    "total_gb": 500.0,
    "used_gb": 12.5,
    "free_gb": 487.5,
    "usage_percent": 2.5
  },
  "db_connected": true,
  "total_images": 156,
  "total_students": 35
}
```

---

## 7. Pydantic Schemas (schemas.py)

```python
from pydantic import BaseModel


# === Upload ===

class UploadResponse(BaseModel):
    image_path: str
    file_size: int
    stored_at: str


# === Image List ===

class CardImageInfo(BaseModel):
    card_id: int
    image_path: str
    thumbnail_path: str | None = None
    file_size: int
    created_at: str

class ImageListResponse(BaseModel):
    student_id: str
    count: int
    cards: list[CardImageInfo]


# === Metadata ===

class ImageFile(BaseModel):
    image_path: str
    file_size: int

class DimensionsInfo(BaseModel):
    width: int | None = None
    height: int | None = None

class MetadataResponse(BaseModel):
    card_id: int
    student_id: str
    prompt: str | None = None
    model_name: str | None = None
    lora_used: str | None = None
    seed: int | None = None
    steps: int | None = None
    cfg_scale: float | None = None
    dimensions: DimensionsInfo | None = None
    generation_time_ms: int | None = None
    generated_at: str | None = None
    images: dict[str, ImageFile] = {}


# === Health ===

class DiskUsage(BaseModel):
    total_gb: float
    used_gb: float
    free_gb: float
    usage_percent: float

class HealthResponse(BaseModel):
    status: str
    disk_usage: DiskUsage
    db_connected: bool
    total_images: int
    total_students: int
```

---

## 8. 檔案系統操作 (storage.py)

### 8.1 核心功能

```python
import os
from pathlib import Path
from app.config import settings

IMAGE_ROOT = Path(settings.image_root)

# PNG magic number (前 8 bytes)
PNG_MAGIC = b'\x89PNG\r\n\x1a\n'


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
    full_path = IMAGE_ROOT / relative_path
    full_path.parent.mkdir(parents=True, exist_ok=True)
    full_path.write_bytes(file_content)
    return len(file_content)


def validate_png(content: bytes) -> bool:
    """檢查 PNG magic number"""
    return content[:8] == PNG_MAGIC


def resolve_safe_path(image_path: str) -> Path | None:
    """解析路徑並防止 path traversal，回傳安全的完整路徑或 None"""
    full = (IMAGE_ROOT / image_path).resolve()
    if not str(full).startswith(str(IMAGE_ROOT.resolve())):
        return None
    return full
```

### 8.2 磁碟結構

```
/data/
├── images/                             # IMAGE_ROOT
│   └── students/
│       ├── 411570001/
│       │   └── cards/
│       │       ├── card_001.png        # 880×1280 原圖 (~0.5-2MB)
│       │       ├── card_001_thumb.png  # 220×320 縮圖 (~20-50KB)
│       │       ├── card_002.png
│       │       └── card_002_thumb.png
│       └── 411570002/
│           └── cards/
│               └── ...
├── db-storage.sqlite3                  # SQLite 資料庫
└── backups/                            # 備份目錄
    ├── db-storage-20260224.sqlite3
    └── ...
```

---

## 9. 安全性設計

### 9.1 IP 白名單 Middleware

```python
from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.config import settings


class IPWhitelistMiddleware(BaseHTTPMiddleware):
    """根據 endpoint 類型檢查來源 IP"""

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host

        # health 端點不限制
        if request.url.path == "/api/health" or request.url.path == "/":
            return await call_next(request)

        # upload 端點：僅允許 ai-worker
        if request.url.path == "/api/images/upload":
            allowed = settings.allowed_upload_ips.split(",")
            if client_ip not in allowed:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Access denied"},
                )

        # 其他讀取端點：允許 web-server + ai-worker
        else:
            allowed = settings.allowed_read_ips.split(",")
            if client_ip not in allowed:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Access denied"},
                )

        return await call_next(request)
```

### 9.2 Path Traversal 防護

所有 `GET /api/images/{path}` 請求必須：
1. 對路徑做 `resolve()` 取得絕對路徑
2. 檢查解析後的路徑是否仍在 `IMAGE_ROOT` 下
3. 拒絕任何包含 `..` 的路徑

### 9.3 OS 防火牆 (ufw)

```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing

# SSH（僅內網）
sudo ufw allow from 192.168.60.0/24 to any port 22

# API（僅 ai-worker + web-server）
sudo ufw allow from 192.168.60.110 to any port 8000
sudo ufw allow from 192.168.60.111 to any port 8000

sudo ufw enable
```

---

## 10. 錯誤處理

| 操作 | 失敗策略 |
|------|---------|
| 檔案寫入失敗（磁碟滿） | 回 500 + 錯誤訊息，ai-worker 會 fallback 到 mock |
| DB 寫入失敗 | 回 500，但檔案仍保留在磁碟 |
| 檔案已存在（重複上傳） | 覆蓋檔案 + UPDATE DB 記錄（冪等設計） |
| PNG 驗證失敗 | 回 400，拒絕寫入 |
| 路徑不合法 | 回 400，拒絕存取 |

### 冪等性設計

同一張卡牌可能因重試而被上傳多次。upload 端點須：
- `INSERT OR REPLACE` 到 `images` 表（用 `card_id + image_type` 唯一索引）
- 覆蓋磁碟上的舊檔案
- 保證多次上傳同一張圖結果一致

---

## 11. 系統部署

### 11.1 系統套件安裝

```bash
# 基礎工具
sudo apt update && sudo apt upgrade -y
sudo apt install -y python3 python3-pip python3-venv git ufw qemu-guest-agent

# 啟用 qemu-guest-agent（Proxmox 整合）
sudo systemctl enable --now qemu-guest-agent
```

### 11.2 Python 虛擬環境

```bash
# 建立專案目錄
sudo mkdir -p /data/images /data/backups
sudo chown -R $USER:$USER /data

# Clone 或建立專案
cd /home/<user>
mkdir db-storage && cd db-storage

# 建立 venv
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
```

### 11.3 requirements.txt

```
fastapi>=0.115.0
uvicorn[standard]>=0.34.0
pydantic>=2.10.0
pydantic-settings>=2.7.0
aiosqlite>=0.20.0
Pillow>=11.0.0
python-multipart>=0.0.20
pytest>=8.0.0
pytest-asyncio>=0.25.0
httpx>=0.28.0
```

### 11.4 systemd Service

```ini
# /etc/systemd/system/db-storage.service
[Unit]
Description=Scholaverse DB Storage Service
After=network.target

[Service]
Type=simple
User=<user>
WorkingDirectory=/home/<user>/db-storage
ExecStart=/home/<user>/db-storage/venv/bin/uvicorn main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5
Environment=PATH=/home/<user>/db-storage/venv/bin:/usr/local/bin:/usr/bin

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now db-storage
sudo systemctl status db-storage
```

---

## 12. main.py 骨架

```python
"""FastAPI app 入口 — Scholaverse DB Storage"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.database import init_db
from app.routers import health, images, list_images, metadata, upload
from app.security import IPWhitelistMiddleware  # 見第 9 節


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
app.include_router(images.router)
app.include_router(list_images.router)
app.include_router(metadata.router)
app.include_router(health.router)


@app.get("/")
async def root():
    return {
        "service": "Scholaverse DB Storage",
        "version": "0.1.0",
        "docs": "/docs",
    }
```

---

## 13. 與其他 VM 的對接清單

### 13.1 ai-worker 端需要做的變更

在 vm-ai-worker 的 `.env` 中：

```env
USE_MOCK_STORAGE=false         # ← 從 true 改為 false
DB_STORAGE_BASE_URL=http://192.168.60.112:8000
```

ai-worker 現有的 `RealStorageUploader` 已實作對接邏輯，切換環境變數即可。

> **（可選）後續優化**：讓 ai-worker 在 upload 時一併傳送 metadata 欄位（prompt、seed、steps 等），以便 db-storage 記錄完整的生成資訊。

### 13.2 web-server 端需要做的變更

1. **取得圖片**：收到 callback 中的 `image_path` 後，組裝完整 URL：
   ```
   http://192.168.60.112:8000/api/images{image_path}
   ```
   例如：`http://192.168.60.112:8000/api/images/students/411570001/cards/card_042.png`

2. **列出學生卡牌**：
   ```
   GET http://192.168.60.112:8000/api/images/list?student_id=411570001
   ```

3. **取得 metadata**：
   ```
   GET http://192.168.60.112:8000/api/metadata/42
   ```

---

## 14. 常用指令

```bash
# 開發啟動
cd /home/<user>/db-storage
source venv/bin/activate
uvicorn main:app --host 0.0.0.0 --port 8000 --reload

# 測試
pytest tests/ -v

# 健康檢查
curl http://localhost:8000/api/health

# 查看磁碟使用
df -h /data

# systemd 管理
sudo systemctl status db-storage
sudo systemctl restart db-storage
sudo journalctl -u db-storage -f

# SQLite 檢查
sqlite3 /data/db-storage.sqlite3 "SELECT COUNT(*) FROM images;"

# 備份 DB
cp /data/db-storage.sqlite3 /data/backups/db-storage-$(date +%Y%m%d).sqlite3
```

---

## 15. 測試策略

### 15.1 conftest.py 要點

```python
import pytest
import tempfile
from pathlib import Path
from httpx import AsyncClient, ASGITransport
from app.config import settings

@pytest.fixture(autouse=True)
def temp_dirs(tmp_path):
    """每次測試使用臨時目錄"""
    settings.image_root = str(tmp_path / "images")
    settings.db_path = str(tmp_path / "test.sqlite3")
    Path(settings.image_root).mkdir(parents=True)
    return tmp_path

@pytest.fixture
async def client():
    from main import app
    from app.database import init_db
    await init_db()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
```

### 15.2 測試案例清單

| 測試檔案 | 測試項目 |
|----------|---------|
| test_upload.py | 正常上傳 full / thumbnail、重複上傳覆蓋、非 PNG 拒絕、超大檔案拒絕 |
| test_images.py | 正常讀取圖片、404 不存在、path traversal 被擋 |
| test_list_images.py | 列出學生卡牌、空列表、多張卡牌排序 |
| test_metadata.py | 正常查詢、404 不存在、帶/不帶 metadata 的 upload |
| test_storage.py | 檔案操作單元測試（save_file, validate_png, resolve_safe_path） |

---

## 16. 未來擴充

| 項目 | 說明 | 優先級 |
|------|------|--------|
| 遷移 PostgreSQL | 若併發需求超過 SQLite 承受範圍 | 低 |
| 圖片 CDN 快取 | 在 vm-web-server 前加 Cloudflare Cache | 中 |
| DELETE /api/images | 學生刪除卡牌時清理圖片 | 中 |
| 自動清理過期圖片 | cron job 清除超過 N 天未使用的圖片 | 低 |
| DB 自動備份 | cron job 定期備份 SQLite 到 /data/backups/ | 高 |
| 磁碟空間告警 | 當使用率 > 80% 時發出警告 | 中 |

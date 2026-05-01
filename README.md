# Scholaverse DB Storage

Scholaverse 學習歷程卡牌平台的圖片儲存與 Metadata 服務。

## 角色

三台 VM 架構中的儲存節點（`192.168.60.112`），負責：
- 接收 ai-worker 上傳的卡牌圖片（原圖 + 縮圖）
- 提供 web-server 查詢卡牌列表、讀取圖片與 metadata

## 技術棧

- **框架**：FastAPI + uvicorn
- **資料庫**：SQLite（aiosqlite，WAL 模式）
- **儲存**：本機磁碟 `/data/images/`

## API 端點

| 方法 | 路徑 | 說明 |
|------|------|------|
| POST | `/api/images/upload` | 上傳卡牌圖片 |
| GET | `/api/images/{path}` | 讀取圖片檔案 |
| GET | `/api/images/list` | 列出學生所有卡牌 |
| GET | `/api/metadata/{card_id}` | 取得卡牌生成 metadata |
| GET | `/api/health` | 健康檢查 |

## 快速開始

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # 依環境修改設定
uvicorn main:app --host 0.0.0.0 --port 8000
```

## 測試

```bash
pytest tests/ -v
```

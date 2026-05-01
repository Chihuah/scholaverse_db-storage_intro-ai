from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from app.config import settings


class IPWhitelistMiddleware(BaseHTTPMiddleware):
    """根據 endpoint 類型檢查來源 IP"""

    async def dispatch(self, request: Request, call_next):
        client_ip = request.client.host

        # health 端點和根路徑不限制
        if request.url.path in ("/api/health", "/"):
            return await call_next(request)

        # upload 端點：僅允許 ai-worker
        if request.url.path == "/api/images/upload":
            allowed = [ip.strip() for ip in settings.allowed_upload_ips.split(",")]
            if client_ip not in allowed:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Access denied"},
                )

        # 其他讀取端點：允許 web-server + ai-worker
        else:
            allowed = [ip.strip() for ip in settings.allowed_read_ips.split(",")]
            if client_ip not in allowed:
                return JSONResponse(
                    status_code=403,
                    content={"detail": "Access denied"},
                )

        return await call_next(request)

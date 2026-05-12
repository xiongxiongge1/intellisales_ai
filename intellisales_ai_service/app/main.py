import json
import logging
import time
from typing import Any
from urllib.parse import unquote
from uuid import uuid4

from fastapi import FastAPI, Request
from starlette.responses import JSONResponse

from app.api.v1.router import api_router
from app.core.config import get_settings


class AsciiJSONResponse(JSONResponse):
    """把中文响应转成 Unicode 转义，避免小程序 uploadFile 把 UTF-8 误解成乱码。"""

    def render(self, content: Any) -> bytes:
        return json.dumps(
            content,
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")


def configure_logging() -> None:
    """配置本地开发日志，让终端能直接看到接口调用和识别结果。"""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )


def get_request_user(request: Request) -> tuple[str, str]:
    """从请求头中提取调用用户，前端暂未登录时使用开发默认用户。"""
    user_id = request.headers.get("x-user-id") or "dev-user"
    raw_user_name = request.headers.get("x-user-name") or "dev-user"
    return user_id, unquote(raw_user_name)


def create_app() -> FastAPI:
    configure_logging()
    settings = get_settings()
    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        default_response_class=AsciiJSONResponse,
    )

    @application.middleware("http")
    async def log_request(request: Request, call_next):
        """记录每一次 HTTP 接口调用，方便开发时追踪小程序请求。"""
        logger = logging.getLogger("intellisales.request")
        start_time = time.perf_counter()
        user_id, user_name = get_request_user(request)
        request_id = request.headers.get("x-request-id") or f"req_{uuid4().hex}"
        request.state.request_id = request_id
        logger.info(
            "接口调用开始 request_id=%s user_id=%s user_name=%s method=%s path=%s client=%s",
            request_id,
            user_id,
            user_name,
            request.method,
            request.url.path,
            request.client.host if request.client else "-",
        )
        response = await call_next(request)
        content_type = response.headers.get("content-type", "")
        if content_type.startswith("application/json") and "charset=" not in content_type:
            response.headers["content-type"] = "application/json; charset=utf-8"
        duration_ms = int((time.perf_counter() - start_time) * 1000)
        response.headers["x-request-id"] = request_id
        logger.info(
            "接口调用完成 request_id=%s user_id=%s user_name=%s method=%s path=%s "
            "status=%s duration_ms=%s",
            request_id,
            user_id,
            user_name,
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
        )
        return response

    application.include_router(api_router, prefix="/api/v1")
    return application


app = create_app()

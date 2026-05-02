"""
审计中间件 - 记录谁问了什么
"""
import logging
from datetime import datetime

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = datetime.now()

        user_id = request.headers.get("X-User-ID", "anonymous")
        session_id = request.headers.get("X-Session-ID", "")

        response = await call_next(request)

        duration = (datetime.now() - start_time).total_seconds()

        logger.info(
            f"audit: user={user_id} session={session_id} "
            f"method={request.method} path={request.url.path} "
            f"duration={duration:.3f}s status={response.status_code}"
        )

        return response
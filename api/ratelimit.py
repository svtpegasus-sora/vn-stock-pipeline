"""Per-client request limit: a sliding window held in memory (one process, no Redis needed for a local API)."""
from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

EXEMPT = ("/health", "/docs", "/redoc", "/openapi.json")


class RateLimit(BaseHTTPMiddleware):
    def __init__(self, app, limit: int = 60, window: float = 60.0, clock=time.monotonic):
        super().__init__(app)
        self.limit, self.window, self.clock = limit, window, clock
        self.hits: dict[str, deque[float]] = defaultdict(deque)
        self.lock = threading.Lock()

    async def dispatch(self, request: Request, call_next):
        if self.limit <= 0 or request.url.path.startswith(EXEMPT):
            return await call_next(request)
        key = request.client.host if request.client else "unknown"
        now = self.clock()
        with self.lock:
            q = self.hits[key]
            while q and q[0] <= now - self.window:
                q.popleft()
            if len(q) >= self.limit:
                retry = max(1, math.ceil(q[0] + self.window - now))
                return JSONResponse(
                    status_code=429,
                    headers={"Retry-After": str(retry), "X-RateLimit-Limit": str(self.limit), "X-RateLimit-Remaining": "0"},
                    content={"error": {"code": "rate_limited", "details": {"retry_after_seconds": retry},
                                       "message": f"Quá {self.limit} lượt gọi trong {int(self.window)} giây. "
                                                  f"Thử lại sau {retry} giây."}})
            q.append(now)
            remaining = self.limit - len(q)
        response = await call_next(request)
        response.headers["X-RateLimit-Limit"] = str(self.limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        return response

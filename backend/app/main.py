"""报得上 API 入口。"""

from __future__ import annotations

import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import config, db
from .routers import chat, jobs, misc, profile

# 每 IP 的限流窗口：(次数, 秒)
RATE_LIMITS = {
    "/api/chat": (10, 60),
    "/api/resume": (5, 3600),
    "*": (120, 60),
}
_hits: dict[tuple[str, str], deque] = defaultdict(deque)


@asynccontextmanager
async def lifespan(app: FastAPI):
    config.ensure_dirs()
    try:
        db.init_db()
    except Exception as exc:  # noqa: BLE001
        # 数据损坏不应导致整站不可用：记录后继续，健康检查会暴露 jobs_count=0
        print(f"[startup] db init failed: {exc}")
    yield


app = FastAPI(title="报得上 API", version=config.VERSION, lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8080",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    """轻量内存限流：对话 10 次/分、上传 5 次/时、其余 120 次/分。"""
    path = request.url.path
    if not path.startswith("/api/"):
        return await call_next(request)

    bucket = path if path in ("/api/chat", "/api/resume") else "*"
    limit, window = RATE_LIMITS[bucket]
    # 经 Nginx 反代时 client.host 是容器 IP；优先用 Nginx 注入的真实来源
    client = (
        request.headers.get("x-real-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    key = (client, bucket)
    now = time.time()
    hits = _hits[key]
    while hits and now - hits[0] > window:
        hits.popleft()
    if len(hits) >= limit:
        return JSONResponse(
            {"detail": "请求过于频繁，请稍后再试"}, status_code=429
        )
    hits.append(now)
    return await call_next(request)


app.include_router(jobs.router)
app.include_router(profile.router)
app.include_router(chat.router)
app.include_router(misc.router)


@app.get("/api/health")
def health() -> dict:
    count = 0
    try:
        conn = db.connect()
        try:
            count = db.jobs_count(conn)
        finally:
            conn.close()
    except Exception:  # noqa: BLE001
        pass
    return {
        "ok": True,
        "commit": config.GIT_SHA,
        "version": config.VERSION,
        "jobs_count": count,
    }

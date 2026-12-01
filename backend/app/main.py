"""报得上 API 入口。"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from . import config, db
from .routers import chat, jobs, misc, profile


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

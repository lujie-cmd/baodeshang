"""报得上 API 入口。

P0 阶段只提供健康检查与版本号，用于验证部署链路。
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

VERSION = "0.1.0"
GIT_SHA = os.getenv("GIT_SHA", "dev")

app = FastAPI(title="报得上 API", version=VERSION)

# 开发期允许本地前端跨域；生产同域部署不会触发 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    """部署验证：返回版本与服务状态。"""
    return {
        "ok": True,
        "commit": GIT_SHA,
        "version": VERSION,
        "jobs_count": 0,
    }

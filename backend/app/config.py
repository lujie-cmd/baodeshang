"""运行配置。所有路径默认指向仓库 data/，服务器上由 volume 挂载。"""

from __future__ import annotations

import os
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
BACKEND_DIR = APP_DIR.parent
REPO_DIR = BACKEND_DIR.parent

DATA_DIR = Path(os.getenv("DATA_DIR", REPO_DIR / "data"))
DB_PATH = Path(os.getenv("DB_PATH", DATA_DIR / "app.db"))
UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", DATA_DIR / "uploads"))
JOBS_JSONL = Path(os.getenv("JOBS_JSONL", DATA_DIR / "jobs.jsonl"))
EVAL_RESULT = Path(os.getenv("EVAL_RESULT", DATA_DIR / "eval_results.json"))

DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "").strip()
DEEPSEEK_BASE_URL = os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/")
DEEPSEEK_MODEL = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT", "60"))

DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo@baodeshang.local")
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "demo-2027")

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PDF_PAGES = 20
ALLOWED_EXT = {
    ".pdf", ".docx", ".doc", ".txt", ".md", ".markdown", ".html", ".htm", ".rtf",
    ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff",
}

VERSION = "0.3.0"
GIT_SHA = os.getenv("GIT_SHA", "dev")


def ensure_dirs() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

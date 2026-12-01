"""专业目录映射：专业 -> 专业类 -> 门类。

只覆盖常见专业，未收录一律返回 None（判定时视为"需核对"，不猜）。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "major_catalog.json"


@lru_cache(maxsize=1)
def _catalog() -> dict:
    return json.loads(CATALOG_PATH.read_text(encoding="utf-8"))


def lookup(major: str | None) -> dict | None:
    """返回 {"category": ..., "discipline": ...} 或 None。"""
    if not major:
        return None
    data = _catalog()
    key = major.strip()
    if key in data["majors"]:
        return data["majors"][key]
    # 去掉括号说明，如 "计算机科学与技术（卓越班）"
    base = key.split("（")[0].split("(")[0].strip()
    return data["majors"].get(base)


def categories() -> set[str]:
    return set(_catalog()["categories"])


def disciplines() -> set[str]:
    return set(_catalog()["disciplines"])

"""专业目录映射：专业 -> 专业类 -> 门类。

只覆盖常见专业，未收录一律返回 None（判定时视为"需核对"，不猜）。
"""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parent.parent / "data" / "major_catalog.json"


# 口语简称 -> 目录专业名（只收录常见、无歧义的）
ALIASES = {
    "数据科学": "数据科学与大数据技术",
    "大数据": "数据科学与大数据技术",
    "计科": "计算机科学与技术",
    "计算机": "计算机科学与技术",
    "软工": "软件工程",
    "电子信息": "电子信息工程",
    "电气": "电气工程及其自动化",
    "机械": "机械设计制造及其自动化",
    "会计": "会计学",
    "财管": "财务管理",
    "人力资源": "人力资源管理",
    "金融": "金融学",
    "统计": "统计学",
    "数学": "数学与应用数学",
    "英语": "英语",
    "新闻": "新闻学",
    "法学": "法学",
    "土木": "土木工程",
    "化工": "化学工程与工艺",
}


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
    if key in ALIASES:
        return data["majors"].get(ALIASES[key])
    # 去掉括号说明，如 "计算机科学与技术（卓越班）"
    base = key.split("（")[0].split("(")[0].strip()
    return data["majors"].get(base)


def canonical(major: str | None) -> str | None:
    """把简称还原成目录专业名。"""
    if not major:
        return None
    key = major.strip()
    if key in _catalog()["majors"]:
        return key
    return ALIASES.get(key)


def categories() -> set[str]:
    return set(_catalog()["categories"])


def disciplines() -> set[str]:
    return set(_catalog()["disciplines"])

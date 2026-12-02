"""岗位检索、推荐与对比。"""

from __future__ import annotations

import sqlite3
from datetime import date

from ..db import row_to_job
from . import eligibility, scoring


def _today_iso() -> str:
    return date.today().isoformat()


def list_jobs(
    conn: sqlite3.Connection,
    *,
    q: str | None = None,
    city: str | None = None,
    degree: str | None = None,
    nature: str | None = None,
    position_type: str | None = None,
    deadline_days: int | None = None,
    eligible_only: bool = False,
    page: int = 1,
    size: int = 20,
) -> dict:
    if deadline_days is not None:
        deadline_days = int(deadline_days)
    where = ["1=1"]
    params: list = []

    if q:
        like = f"%{q}%"
        where.append("(title LIKE ? OR company LIKE ? OR major_text LIKE ?)")
        params += [like, like, like]
    if city:
        where.append("(city LIKE ? OR province LIKE ? OR location_text LIKE ?)")
        params += [f"%{city}%"] * 3
    if degree:
        level = {"大专": 3, "本科": 4, "硕士": 5, "博士": 6}.get(degree)
        if level:
            where.append("(degree_level IS NULL OR degree_level <= ?)")
            params.append(level)
    if nature:
        where.append("company_nature LIKE ?")
        params.append(f"%{nature}%")
    if position_type:
        where.append("position_type = ?")
        params.append(position_type)
    if deadline_days is not None:
        where.append("deadline_at IS NOT NULL AND deadline_at >= ? AND deadline_at <= date(?, '+%d day')" % deadline_days)
        params.append(_today_iso())
        params.append(_today_iso())

    clause = " AND ".join(where)
    total = conn.execute(f"SELECT COUNT(*) FROM jobs WHERE {clause}", params).fetchone()[0]
    offset = max(0, (page - 1) * size)
    rows = conn.execute(
        f"""
        SELECT * FROM jobs WHERE {clause}
        ORDER BY (deadline_at IS NULL), deadline_at ASC, published_at DESC
        LIMIT ? OFFSET ?
        """,
        params + [size, offset],
    ).fetchall()
    items = [row_to_job(r) for r in rows]
    if eligible_only:
        items = [
            j for j in items
            if eligibility.evaluate(j, {})["verdict"] != "ineligible"
        ]
    return {"items": items, "total": total, "page": page, "size": size}


def fetch_many(conn: sqlite3.Connection, ids: list[str]) -> list[dict]:
    if not ids:
        return []
    placeholders = ",".join("?" for _ in ids)
    rows = conn.execute(
        f"SELECT * FROM jobs WHERE id IN ({placeholders})", ids
    ).fetchall()
    by_id = {r["id"]: row_to_job(r) for r in rows}
    return [by_id[i] for i in ids if i in by_id]


def recommend(
    conn: sqlite3.Connection,
    profile: dict,
    *,
    limit: int = 8,
    deadline_days: int | None = None,
    include_review: bool = True,
) -> dict:
    """从岗位库中筛选候选，按资格 + 匹配分排序。

    往届生（超过两年择业期）自动切换到社招池，并给出明确提示。
    """
    fresh = eligibility.freshness(profile)
    types = ("社招",) if fresh["category"] == "往届" else ("校招", "实习")
    placeholders = ",".join("?" for _ in types)
    where = [f"position_type IN ({placeholders})"]
    params: list = list(types)
    where.append("(deadline_at IS NULL OR deadline_at >= ?)")
    params.append(_today_iso())
    if deadline_days is not None:
        where.append("deadline_at IS NOT NULL AND deadline_at <= date(?, '+%d day')" % deadline_days)
        params.append(_today_iso())

    # 城市偏好不在这里硬过滤：交给打分的城市分项，避免"偏好城市没岗位就返回空"
    rows = conn.execute(
        f"SELECT * FROM jobs WHERE {' AND '.join(where)} "
        "ORDER BY (deadline_at IS NULL), deadline_at ASC LIMIT 400",
        params,
    ).fetchall()

    candidates = []
    for row in rows:
        job = row_to_job(row)
        verdict = eligibility.evaluate(job, profile)
        if verdict["verdict"] == "ineligible":
            continue
        if verdict["verdict"] == "needs_review" and not include_review:
            continue
        scored = scoring.score(job, profile)
        candidates.append({"job": job, "eligibility": verdict, "scoring": scored})

    candidates.sort(
        key=lambda c: (
            0 if c["eligibility"]["verdict"] == "eligible" else 1,
            -c["scoring"]["total"],
            c["job"].get("deadline_at") or "9999-12-31",
        )
    )
    top = candidates[:limit]
    if fresh["category"] == "往届":
        note = f"{fresh['note']}；以下为社招岗位，待确认项需核对原公告"
    elif fresh["category"] == "择业期":
        note = f"{fresh['note']}；已按校招/实习筛选，待确认项需核对原公告"
    else:
        note = "只展示硬性条件不冲突的岗位；待确认项需核对原公告"
    prefs = [p for p in ((profile.get("preferences") or {}).get("cities") or []) if p]
    if prefs and top and not any(
        p in (c["job"].get("city") or "") or p in (c["job"].get("province") or "")
        for c in top
        for p in prefs
    ):
        note += f"；当前库中 {'、'.join(prefs)} 暂无匹配你画像的可报岗位，已按匹配度推荐其他城市"
    return {
        "items": top,
        "total_candidates": len(candidates),
        "note": note,
        "freshness": fresh,
    }


def compare(conn: sqlite3.Connection, ids: list[str], profile: dict) -> dict:
    jobs = fetch_many(conn, ids)
    out = []
    for job in jobs:
        out.append(
            {
                "job": job,
                "eligibility": eligibility.evaluate(job, profile),
                "scoring": scoring.score(job, profile),
            }
        )
    return {"items": out}


def stats(conn: sqlite3.Connection) -> dict:
    total = conn.execute("SELECT COUNT(*) FROM jobs").fetchone()[0]
    def group(col: str) -> dict:
        rows = conn.execute(
            f"SELECT {col} AS k, COUNT(*) AS n FROM jobs GROUP BY {col} ORDER BY n DESC LIMIT 12"
        ).fetchall()
        return {r["k"]: r["n"] for r in rows if r["k"]}

    latest = conn.execute("SELECT MAX(last_seen_at) FROM jobs").fetchone()[0]
    earliest = conn.execute("SELECT MIN(first_seen_at) FROM jobs").fetchone()[0]
    return {
        "total": total,
        "by_type": group("position_type"),
        "by_nature": group("company_nature"),
        "by_province": group("province"),
        "fetched_at": latest,
        "first_seen_at": earliest,
    }

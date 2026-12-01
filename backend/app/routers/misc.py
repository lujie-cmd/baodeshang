from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response

from .. import config, db
from ..deps import bind_user, current_user
from ..services import llm, rewrite_guard, search

router = APIRouter(prefix="/api", tags=["misc"])

REWRITE_PROMPT = """你是中文简历改写助手。只输出改写后的段落，不要解释。

硬性规则：
1. 只能重排、压缩、强化原文已有的表达，不得新增数字、指标、单位、学校、学历、证书、职务。
2. 不得编造与目标岗位相关但原文没有的经历。
3. 语言简洁、面向央国企校招，避免夸张词。
"""


@router.post("/auth/demo")
def demo_login(payload: dict, user=Depends(current_user)):
    email = (payload.get("email") or "").strip()
    password = payload.get("password") or ""
    if email != config.DEMO_EMAIL or password != config.DEMO_PASSWORD:
        raise HTTPException(status_code=401, detail="邮箱或密码不正确")
    bind_user(user["session_id"], "demo")
    return {"ok": True, "user_id": "demo"}


@router.get("/tracker")
def get_tracker(user=Depends(current_user)):
    conn = db.connect()
    try:
        rows = conn.execute(
            """
            SELECT t.job_id, t.status, t.note, t.updated_at,
                   j.title, j.company, j.city, j.deadline_text, j.detail_url,
                   j.position_type, j.degree_text
            FROM tracker t LEFT JOIN jobs j ON j.id = t.job_id
            WHERE t.user_id = ? ORDER BY t.updated_at DESC
            """,
            (user["user_id"],),
        ).fetchall()
        return {"items": [dict(r) for r in rows]}
    finally:
        conn.close()


@router.post("/tracker")
def upsert_tracker(payload: dict, user=Depends(current_user)):
    job_id = payload.get("job_id")
    status = payload.get("status") or "saved"
    if status not in ("saved", "preparing", "applied", "interview", "closed"):
        raise HTTPException(status_code=400, detail="无效状态")
    conn = db.connect()
    try:
        if not db.get_job(conn, job_id or ""):
            raise HTTPException(status_code=404, detail="岗位不存在")
        conn.execute(
            """
            INSERT INTO tracker (user_id, job_id, status, note, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(user_id, job_id) DO UPDATE SET
              status = excluded.status, note = excluded.note, updated_at = excluded.updated_at
            """,
            (user["user_id"], job_id, status, payload.get("note"), db.now()),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@router.delete("/tracker/{job_id}")
def delete_tracker(job_id: str, user=Depends(current_user)):
    conn = db.connect()
    try:
        conn.execute(
            "DELETE FROM tracker WHERE user_id = ? AND job_id = ?",
            (user["user_id"], job_id),
        )
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@router.post("/compare")
def compare(payload: dict, user=Depends(current_user)):
    ids = [i for i in (payload.get("job_ids") or []) if i][:3]
    if len(ids) < 2:
        raise HTTPException(status_code=400, detail="至少选择两个岗位")
    conn = db.connect()
    try:
        profile = db.get_profile(conn, user["user_id"])
        return search.compare(conn, ids, profile)
    finally:
        conn.close()


@router.post("/rewrite")
async def rewrite(payload: dict, user=Depends(current_user)):
    job_id = payload.get("job_id")
    text = (payload.get("text") or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="原文为空")

    conn = db.connect()
    try:
        job = db.get_job(conn, job_id or "")
    finally:
        conn.close()

    if not llm.available():
        return {
            "rewritten": text,
            "blocked": False,
            "violations": [],
            "note": "未配置模型 key，已返回原文；配置后可生成改写建议",
        }

    user_prompt = (
        f"目标岗位：{job.get('title') if job else '未指定'}\n"
        f"岗位要求：{job.get('major_text') if job else ''}；{job.get('degree_text') if job else ''}\n"
        f"原文：\n{text}\n\n请在不新增任何事实的前提下改写。"
    )
    try:
        rewritten = await llm.complete(
            [
                {"role": "system", "content": REWRITE_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.3,
            max_tokens=800,
        )
    except llm.LLMError as exc:
        raise HTTPException(status_code=503, detail=f"模型不可用：{exc}") from exc

    guard = rewrite_guard.check(text, rewritten)
    return {
        "rewritten": rewritten,
        "safe_text": text if guard["blocked"] else rewritten,
        **guard,
    }


@router.get("/eval")
def eval_report():
    if not config.EVAL_RESULT.exists():
        return {"status": "not_run", "message": "评测尚未运行"}
    return json.loads(config.EVAL_RESULT.read_text(encoding="utf-8"))

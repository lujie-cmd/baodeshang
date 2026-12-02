from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import StreamingResponse

from .. import db
from ..agent import orchestrator
from ..deps import resolve_session
from ..services import llm

router = APIRouter(prefix="/api", tags=["chat"])


def sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _chunk(text: str, size: int = 28):
    for i in range(0, len(text), size):
        yield text[i : i + size]


def _jobs_payload(context: dict) -> list[dict]:
    payload = []
    for job in context["jobs"]:
        verdict = context["verdicts"].get(job["id"], {})
        scored = context.get("scoring", {}).get(job["id"], {})
        payload.append(
            {
                "id": job["id"],
                "title": job.get("title"),
                "company": job.get("company"),
                "company_nature": job.get("company_nature"),
                "city": job.get("city"),
                "degree_text": job.get("degree_text"),
                "major_text": job.get("major_text"),
                "position_type": job.get("position_type"),
                "deadline_text": job.get("deadline_text"),
                "detail_url": job.get("detail_url"),
                "verdict": verdict.get("verdict"),
                "verdict_label": verdict.get("verdict_label"),
                "summary": verdict.get("summary"),
                "unknowns": verdict.get("unknowns") or [],
                "score": scored.get("total"),
            }
        )
    return payload


@router.post("/chat")
async def chat(payload: dict, request: Request):
    message = (payload.get("message") or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="消息为空")

    session_id, user_id, cookie_header = resolve_session(request)

    async def gen():
        conn = db.connect()
        try:
            profile = db.get_profile(conn, user_id)
            hints = orchestrator.profile_hints(message)
            hint_note = None
            if hints:
                profile = orchestrator.merge_profile(profile, hints)
                db.save_profile(conn, user_id, profile, {"source": "chat", "hints": hints})
                hint_note = "已根据你的描述更新画像：" + orchestrator.describe_hints(hints)

            history = db.history(conn, session_id)
            context = orchestrator.prepare(conn, message, profile)
            jobs = _jobs_payload(context)

            notice = (
                "；".join(
                    n
                    for n in [hint_note, context.get("fresh_note"), context.get("note")]
                    if n
                )
                or None
            )
            yield sse(
                "meta",
                {
                    "intent": context["intent"],
                    "jobs": jobs,
                    "llm": llm.available(),
                    "notice": notice,
                    "freshness": context.get("freshness"),
                },
            )

            answer = ""
            # 没有岗位事实时不交给模型，避免它从历史对话里翻出旧岗位编造推荐
            use_llm = llm.available() and not (
                context["intent"] in ("recommend", "deadline") and not context["jobs"]
            )
            if use_llm:
                try:
                    messages = orchestrator.messages_for(context, profile, history)
                    async for delta in llm.stream(messages):
                        answer += delta
                        yield sse("delta", {"text": delta})
                except llm.LLMError as exc:
                    yield sse("notice", {"message": f"模型暂不可用，已切换规则模式：{exc}"})
                    answer = ""

            if not answer.strip():
                text = orchestrator.fallback_answer(context, profile)
                for chunk in _chunk(text):
                    yield sse("delta", {"text": chunk})
                answer = text

            citations = orchestrator.citations_for(context)
            db.add_message(conn, session_id, "user", message)
            db.add_message(conn, session_id, "assistant", answer, citations, jobs)
            conn.commit()

            yield sse("citations", {"items": citations})
            yield sse("done", {"intent": context["intent"], "jobs": jobs})
        except Exception as exc:  # noqa: BLE001
            yield sse("error", {"message": str(exc)})
        finally:
            conn.close()

    headers = {
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    if cookie_header:
        headers["Set-Cookie"] = cookie_header

    return StreamingResponse(gen(), media_type="text/event-stream", headers=headers)


@router.get("/chat")
def current_chat(request: Request):
    """当前会话的完整对话（含岗位卡片），用于切页/刷新后恢复。"""
    session_id, _, _ = resolve_session(request)
    conn = db.connect()
    try:
        return {"session_id": session_id, "items": db.history(conn, session_id, limit=100)}
    finally:
        conn.close()


@router.get("/chat/{session_id}")
def chat_history(session_id: str):
    conn = db.connect()
    try:
        return {"items": db.history(conn, session_id, limit=100)}
    finally:
        conn.close()

"""会话与用户解析：匿名 Cookie 会话 + 演示账号。"""

from __future__ import annotations

import sqlite3
import uuid

from fastapi import Request, Response

from . import db

COOKIE = "bs_session"


def current_user(request: Request, response: Response) -> dict:
    session_id = request.cookies.get(COOKIE)
    if not session_id:
        session_id = uuid.uuid4().hex
        response.set_cookie(
            COOKIE, session_id, httponly=True, samesite="lax", max_age=30 * 86400
        )
    conn = db.connect()
    try:
        user_id = db.session_user(conn, session_id) or f"anon-{session_id}"
        db.ensure_session(conn, session_id, user_id)
        conn.commit()
    finally:
        conn.close()
    return {"session_id": session_id, "user_id": user_id}


def resolve_session(request: Request, response: Response | None = None) -> tuple[str, str, str | None]:
    """返回 (session_id, user_id, 需要写回的 Set-Cookie 头)。

    流式响应不能用依赖注入的 Response，所以这里显式返回 Cookie 头。
    """
    session_id = request.cookies.get(COOKIE)
    cookie_header = None
    if not session_id:
        session_id = uuid.uuid4().hex
        cookie_header = (
            f"{COOKIE}={session_id}; HttpOnly; Max-Age={30 * 86400}; Path=/; SameSite=lax"
        )
        if response is not None:
            response.set_cookie(
                COOKIE, session_id, httponly=True, samesite="lax", max_age=30 * 86400
            )
    conn = db.connect()
    try:
        user_id = db.session_user(conn, session_id) or f"anon-{session_id}"
        db.ensure_session(conn, session_id, user_id)
        conn.commit()
    finally:
        conn.close()
    return session_id, user_id, cookie_header


def bind_user(session_id: str, user_id: str) -> None:
    conn = db.connect()
    try:
        db.ensure_session(conn, session_id, user_id)
        conn.execute("UPDATE sessions SET user_id = ? WHERE session_id = ?", (user_id, session_id))
        conn.commit()
    finally:
        conn.close()


def profile_of(conn: sqlite3.Connection, user_id: str) -> dict:
    return db.get_profile(conn, user_id)

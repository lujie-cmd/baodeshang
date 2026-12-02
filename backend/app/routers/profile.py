from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile

from .. import config, db
from ..deps import current_user
from ..parse.office import ParseError
from ..services import eligibility, resume_parse

router = APIRouter(prefix="/api", tags=["profile"])


def _merge(base: dict, patch: dict) -> dict:
    out = {**base}
    for key, value in (patch or {}).items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = {**out[key], **value}
        else:
            out[key] = value
    return out


@router.get("/profile")
def get_profile(user=Depends(current_user)):
    conn = db.connect()
    try:
        profile = db.get_profile(conn, user["user_id"])
        diffs = conn.execute(
            "SELECT patch, created_at FROM profile_diffs WHERE user_id = ? ORDER BY id DESC LIMIT 10",
            (user["user_id"],),
        ).fetchall()
        return {
            "profile": profile,
            "diffs": [dict(d) for d in diffs],
            "freshness": eligibility.freshness(profile),
        }
    finally:
        conn.close()


@router.patch("/profile")
def patch_profile(payload: dict, user=Depends(current_user)):
    conn = db.connect()
    try:
        current = db.get_profile(conn, user["user_id"])
        updated = _merge(current, payload.get("patch") or payload)
        db.save_profile(conn, user["user_id"], updated, payload.get("patch") or payload)
        conn.commit()
        return {"profile": updated}
    finally:
        conn.close()


@router.delete("/profile")
def reset_profile(user=Depends(current_user)):
    conn = db.connect()
    try:
        conn.execute("DELETE FROM profiles WHERE user_id = ?", (user["user_id"],))
        conn.execute("DELETE FROM profile_diffs WHERE user_id = ?", (user["user_id"],))
        rows = conn.execute(
            "SELECT id FROM uploads WHERE user_id = ?", (user["user_id"],)
        ).fetchall()
        for row in rows:
            for path in config.UPLOAD_DIR.glob(f"{row['id']}.*"):
                path.unlink(missing_ok=True)
        conn.execute("DELETE FROM uploads WHERE user_id = ?", (user["user_id"],))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()


@router.post("/resume")
async def upload_resume(
    file: UploadFile = File(...),
    user=Depends(current_user),
):
    filename = file.filename or "resume"
    ext = Path(filename).suffix.lower()
    if ext not in config.ALLOWED_EXT:
        raise HTTPException(status_code=400, detail=f"不支持的文件类型：{ext or '未知'}")

    raw = await file.read()
    if len(raw) > config.MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="文件超过 10MB")
    if not raw:
        raise HTTPException(status_code=400, detail="文件为空")

    upload_id = uuid.uuid4().hex
    path = config.UPLOAD_DIR / f"{upload_id}{ext}"
    path.write_bytes(raw)

    try:
        parsed = await resume_parse.parse_file(path)
    except ParseError as exc:
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail=f"解析失败：{exc}") from exc

    conn = db.connect()
    try:
        conn.execute(
            """
            INSERT INTO uploads (id, user_id, filename, mime, size, sha1, parsed_at, status, error, extract)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                upload_id, user["user_id"], filename, file.content_type, len(raw),
                hashlib.sha1(raw).hexdigest(), db.now(),
                "ok" if parsed.get("text") else "partial",
                "; ".join(parsed.get("warnings") or []) or None,
                __import__("json").dumps(parsed, ensure_ascii=False),
            ),
        )
        conn.commit()
    finally:
        conn.close()

    preview = parsed.get("text_preview") or ""
    return {
        "upload_id": upload_id,
        "filename": filename,
        "method": parsed.get("method"),
        "warnings": parsed.get("warnings") or [],
        "extract": parsed.get("extract"),
        "text_preview": preview,
        "ocr_available": parsed.get("ocr_available"),
    }


@router.post("/resume/{upload_id}/confirm")
def confirm_resume(upload_id: str, payload: dict, user=Depends(current_user)):
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT * FROM uploads WHERE id = ? AND user_id = ?",
            (upload_id, user["user_id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="上传记录不存在")
        extract = payload.get("extract")
        if not extract:
            raise HTTPException(status_code=400, detail="缺少确认后的字段")
        profile = resume_parse.to_profile(extract)
        db.save_profile(conn, user["user_id"], profile, {"source": "resume", "upload_id": upload_id})
        conn.commit()
        return {"profile": profile}
    finally:
        conn.close()


@router.delete("/resume/{upload_id}")
def delete_resume(upload_id: str, user=Depends(current_user)):
    conn = db.connect()
    try:
        row = conn.execute(
            "SELECT id FROM uploads WHERE id = ? AND user_id = ?",
            (upload_id, user["user_id"]),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="上传记录不存在")
        for path in config.UPLOAD_DIR.glob(f"{upload_id}.*"):
            path.unlink(missing_ok=True)
        conn.execute("DELETE FROM uploads WHERE id = ?", (upload_id,))
        conn.commit()
        return {"ok": True}
    finally:
        conn.close()

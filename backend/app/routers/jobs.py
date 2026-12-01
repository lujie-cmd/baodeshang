from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from .. import db
from ..deps import current_user
from ..services import eligibility, scoring, search

router = APIRouter(prefix="/api", tags=["jobs"])


@router.get("/jobs")
def list_jobs(
    q: str | None = None,
    city: str | None = None,
    degree: str | None = None,
    nature: str | None = None,
    position_type: str | None = None,
    deadline_days: int | None = Query(default=None, ge=0, le=365),
    page: int = Query(default=1, ge=1),
    size: int = Query(default=20, ge=1, le=50),
):
    conn = db.connect()
    try:
        return search.list_jobs(
            conn,
            q=q,
            city=city,
            degree=degree,
            nature=nature,
            position_type=position_type,
            deadline_days=deadline_days,
            page=page,
            size=size,
        )
    finally:
        conn.close()


@router.get("/jobs/{job_id}")
def job_detail(
    job_id: str,
    request: Request,
    response: Response,
    user=Depends(current_user),
):
    conn = db.connect()
    try:
        job = db.get_job(conn, job_id)
        if not job:
            raise HTTPException(status_code=404, detail="岗位不存在")
        profile = db.get_profile(conn, user["user_id"])
        return {
            "job": job,
            "eligibility": eligibility.evaluate(job, profile),
            "scoring": scoring.score(job, profile),
            "profile_filled": bool(profile),
        }
    finally:
        conn.close()


@router.post("/eligibility")
def check_eligibility(payload: dict, user=Depends(current_user)):
    job_id = payload.get("job_id")
    conn = db.connect()
    try:
        job = db.get_job(conn, job_id or "")
        if not job:
            raise HTTPException(status_code=404, detail="岗位不存在")
        profile = payload.get("profile") or db.get_profile(conn, user["user_id"])
        return eligibility.evaluate(job, profile)
    finally:
        conn.close()


@router.get("/stats")
def stats():
    conn = db.connect()
    try:
        return search.stats(conn)
    finally:
        conn.close()

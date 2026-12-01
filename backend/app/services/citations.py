"""引用校验：模型给出的每条依据都必须能在数据库里找到对应字段与值。"""

from __future__ import annotations

import re

ALLOWED_FIELDS = {
    "title", "company", "company_nature", "degree_text", "degree_level",
    "major_text", "grad_year", "position_type", "city", "province",
    "deadline_at", "deadline_text", "published_at", "source_badge",
}

FIELD_LABEL = {
    "title": "岗位名称",
    "company": "招聘单位",
    "company_nature": "单位性质",
    "degree_text": "学历要求",
    "major_text": "专业要求",
    "grad_year": "届别",
    "position_type": "招聘类型",
    "city": "工作地点",
    "deadline_at": "截止日期",
    "deadline_text": "截止说明",
    "published_at": "发布时间",
    "source_badge": "来源",
}

_WS = re.compile(r"[\s　]+")


def _norm(value) -> str:
    if value is None:
        return ""
    text = _WS.sub("", str(value)).lower()
    return text.replace("（", "(").replace("）", ")").replace("，", ",")


def validate(citations: list[dict], jobs: dict[str, dict]) -> dict:
    kept: list[dict] = []
    dropped: list[dict] = []

    for raw in citations or []:
        job_id = (raw or {}).get("job_id")
        field = (raw or {}).get("field")
        value = (raw or {}).get("value")
        claim = (raw or {}).get("claim")

        job = jobs.get(job_id or "")
        if not job:
            dropped.append({"reason": "job_not_found", "citation": raw})
            continue
        if field not in ALLOWED_FIELDS:
            dropped.append({"reason": "field_not_allowed", "citation": raw})
            continue
        actual = job.get(field)
        if actual is None or _norm(actual) != _norm(value):
            dropped.append(
                {"reason": "value_mismatch", "citation": raw, "actual": actual}
            )
            continue
        kept.append(
            {
                "job_id": job_id,
                "field": field,
                "field_label": FIELD_LABEL.get(field, field),
                "value": actual,
                "claim": claim,
                "source_url": job.get("detail_url"),
                "fetched_at": job.get("last_seen_at"),
            }
        )

    return {"citations": kept, "dropped": dropped, "ok": not dropped}

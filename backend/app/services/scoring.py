"""匹配打分：只用于排序与解释，不改变资格结论。

每个分项都返回权重、得分与依据，前端可以逐项展开。
"""

from __future__ import annotations

from datetime import date

from . import major as major_catalog


def _norm(value: str | None) -> str:
    return (value or "").strip().replace(" ", "")


def _major_points(job: dict, profile: dict) -> tuple[int, str]:
    edu = profile.get("education") or {}
    user_major = _norm(edu.get("major"))
    majors = [_norm(m) for m in (job.get("major_list") or []) if m]
    if not majors:
        return 8, "岗位未写明专业要求"
    if any("专业不限" in m for m in majors):
        return 20, "专业不限"
    if not user_major:
        return 8, "画像未填专业"
    info = major_catalog.lookup(user_major) or {}
    category = edu.get("major_category") or info.get("category")
    for item in majors:
        if item and (item in user_major or user_major in item):
            return 30, f"字面匹配：{item}"
        if category and item == category:
            return 24, f"专业类匹配：{item}"
    return 6, "专业未命中"


def _degree_points(job: dict, profile: dict) -> tuple[int, str]:
    level = {"大专": 3, "本科": 4, "硕士": 5, "博士": 6}
    user = level.get((profile.get("education") or {}).get("degree") or "")
    req = job.get("degree_level")
    if not user or not req:
        return 7, "学历信息不完整"
    diff = user - req
    if diff == 0:
        return 15, "学历完全匹配"
    if diff == 1:
        return 8, "学历高一级"
    if diff > 1:
        return 3, "学历高两级以上"
    return 0, "学历不足"


def _city_points(job: dict, profile: dict) -> tuple[int, str]:
    prefs = [p for p in ((profile.get("preferences") or {}).get("cities") or []) if p]
    if not prefs:
        return 8, "未设置城市偏好"
    city = _norm(job.get("city"))
    province = _norm(job.get("province"))
    for pref in prefs:
        pref = _norm(pref)
        if pref and (pref == city or pref in city or city in pref):
            return 15, f"首选城市：{pref}"
    for pref in prefs:
        if _norm(pref) and province and _norm(pref) in province:
            return 10, f"同省：{province}"
    return 2, "非偏好城市"


def _nature_points(job: dict, profile: dict) -> tuple[int, str]:
    prefs = [n for n in ((profile.get("preferences") or {}).get("natures") or []) if n]
    nature = _norm(job.get("company_nature"))
    if not prefs:
        return 5, "未设置单位性质偏好"
    if nature and any(_norm(p) == nature for p in prefs):
        return 10, f"偏好单位性质：{nature}"
    return 3, f"单位性质：{nature or '未知'}"


def _skill_points(job: dict, profile: dict) -> tuple[int, str]:
    skills = [s for s in (profile.get("skills") or []) if s]
    if not skills:
        return 5, "画像未填技能"
    text = f"{job.get('title') or ''} {job.get('major_text') or ''}".lower()
    hits = [s for s in skills if s.lower() in text]
    if not hits:
        return 3, "技能未在岗位描述中出现"
    ratio = min(1.0, len(hits) / max(3, len(skills)))
    return round(4 + 16 * ratio), f"命中技能：{'、'.join(hits[:5])}"


def _deadline_points(job: dict, today: date) -> tuple[int, str]:
    raw = job.get("deadline_at")
    if not raw:
        return 4, "无固定截止日期"
    try:
        d = date.fromisoformat(str(raw)[:10])
    except ValueError:
        return 4, "截止日期无法解析"
    days = (d - today).days
    if days < 0:
        return 0, "已截止"
    if days <= 3:
        return 10, f"剩 {days} 天"
    if days <= 7:
        return 6, f"剩 {days} 天"
    return 3, f"剩 {days} 天"


def score(job: dict, profile: dict, today: date | None = None) -> dict:
    today = today or date.today()
    components = [
        {"name": "专业相关度", "weight": 30, "score": 0, "note": ""},
        {"name": "学历贴合", "weight": 15, "score": 0, "note": ""},
        {"name": "城市偏好", "weight": 15, "score": 0, "note": ""},
        {"name": "单位性质", "weight": 10, "score": 0, "note": ""},
        {"name": "技能重合", "weight": 20, "score": 0, "note": ""},
        {"name": "截止紧迫度", "weight": 10, "score": 0, "note": ""},
    ]
    components[0]["score"], components[0]["note"] = _major_points(job, profile)
    components[1]["score"], components[1]["note"] = _degree_points(job, profile)
    components[2]["score"], components[2]["note"] = _city_points(job, profile)
    components[3]["score"], components[3]["note"] = _nature_points(job, profile)
    components[4]["score"], components[4]["note"] = _skill_points(job, profile)
    components[5]["score"], components[5]["note"] = _deadline_points(job, today)

    total = sum(c["score"] for c in components)
    return {
        "total": total,
        "max": sum(c["weight"] for c in components),
        "components": components,
        "note": "分数只用于排序；是否可报以资格判定为准",
    }

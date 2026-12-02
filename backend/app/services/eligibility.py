"""资格判定引擎：纯规则、可复现，不调用任何模型。

输出三态结论 + 逐条依据；卡片未提供的维度进入 caveats（需核对原公告），
不会因为"无法确认"就把岗位判死，也不会假装确认过。
"""

from __future__ import annotations

from datetime import date, datetime

from . import major as major_catalog

DEGREE_LEVEL = {"大专": 3, "本科": 4, "硕士": 5, "博士": 6}
DEGREE_LABEL = {3: "大专", 4: "本科", 5: "硕士", 6: "博士"}

# 岗位卡片不包含的资格维度：一律列为"需核对原公告"
CAVEATS = [
    "政治面貌（党员/预备党员）",
    "外语等级（CET-4/6 及分数线）",
    "年龄要求",
    "院校层次/批次",
    "生源地/户籍",
    "身体条件",
]

VERDICT_LABEL = {
    "eligible": "可报",
    "ineligible": "不可报",
    "needs_review": "待确认",
}


def freshness(profile: dict, today: date | None = None) -> dict:
    """判断应届身份：在读 / 应届 / 择业期 / 往届（超出两年择业期）。

    以毕业年份为主、用户自填身份为辅；毕业超过两年按往届处理。
    """
    today = today or date.today()
    edu = profile.get("education") or {}
    status = (edu.get("status") or "").strip()
    raw_year = edu.get("graduation_year")
    try:
        year = int(raw_year) if raw_year not in (None, "") else None
    except (TypeError, ValueError):
        year = None

    def result(category: str, label: str, note: str, campus: bool | None) -> dict:
        return {
            "category": category,
            "label": label,
            "note": note,
            "campus": campus,
            "graduation_year": year,
        }

    if status == "在读":
        return result("在读", "在读", "在校生，可报校招与实习", True)
    if status == "择业期" and (year is None or year >= today.year - 1):
        return result("择业期", "择业期内", "需确认未落实工作单位，以原公告为准", None)
    if status == "应届" and (year is None or year >= today.year - 1):
        return result("应届", "应届生", f"{year} 届，按应届生处理" if year else "按应届生处理", True)
    if year is None:
        if status == "已毕业":
            return result(
                "未知", "已毕业（缺毕业年份）",
                "缺少毕业年份，无法判断是否仍在择业期，请补充", None,
            )
        return result("未知", "未填写毕业年份", "补充毕业年份后可判断应届身份", None)

    if year > today.year:
        return result("在读", "在读（未毕业）", f"{year} 届，尚未毕业", True)
    if year == today.year:
        if today.month < 7:
            return result("在读", "在读（当年毕业）", f"{year} 届，毕业前按在读处理", True)
        return result(
            "应届", "应届生（当年毕业）", f"{year} 届，按应届生处理；以原公告为准", True
        )
    if year == today.year - 1:
        return result(
            "择业期", "择业期内（毕业一年）",
            f"{year} 届，可能仍在两年择业期；需确认未落实工作单位并核对原公告", None,
        )
    return result(
        "往届", "已不属于应届生",
        f"{year} 届，已不属于应届生：毕业超过两年择业期；校招/实习岗位通常不能报名，建议看社招",
        False,
    )


def _clean(value) -> str:
    return (value or "").strip().replace(" ", "").replace("　", "")


def _parse_date(value) -> date | None:
    if not value:
        return None
    try:
        return datetime.strptime(str(value)[:10], "%Y-%m-%d").date()
    except ValueError:
        return None


def _degree_level_from_text(text: str) -> int | None:
    clean = _clean(text)
    for label, level in DEGREE_LEVEL.items():
        if clean.startswith(label):
            return level
    return None


def _rule(
    rule_id: str,
    dimension: str,
    result: str,
    *,
    requirement=None,
    user=None,
    field=None,
    value=None,
    note=None,
    extra: dict | None = None,
) -> dict:
    item = {
        "id": rule_id,
        "dimension": dimension,
        "result": result,  # pass | fail | unknown
        "requirement": requirement,
        "user": user,
        "evidence": {"field": field, "value": value, "source": "岗位卡片"} if field else None,
    }
    if note:
        item["note"] = note
    if extra:
        item.update(extra)
    return item


def _major_matches(job: dict, profile: dict) -> tuple[str, str, str]:
    """返回 (result, matched_item, note)。"""
    majors = job.get("major_list") or []
    text = _clean(job.get("major_text"))
    if not majors and text:
        majors = [p.strip() for p in text.replace("，", ",").replace("；", ",").replace(";", ",").split(",") if p.strip()]
    if not majors:
        return "unknown", "", "岗位卡片未提供专业要求"

    if any("专业不限" in _clean(item) for item in majors):
        return "pass", "专业不限", ""

    edu = profile.get("education") or {}
    user_major = _clean(edu.get("major"))
    if not user_major:
        return "unknown", "", "画像未填专业"

    info = major_catalog.lookup(user_major) or {}
    category = edu.get("major_category") or info.get("category")
    discipline = info.get("discipline")

    for item in majors:
        clean_item = _clean(item)
        if not clean_item:
            continue
        if clean_item in user_major or user_major in clean_item:
            return "pass", clean_item, "字面匹配"
        if category and clean_item == category:
            return "pass", clean_item, "专业类匹配"
        if discipline and clean_item == discipline:
            return "pass", clean_item, "门类匹配"
    return "unknown", "、".join(majors), "专业是否属于该类别需核对目录"


def evaluate(job: dict, profile: dict, today: date | None = None) -> dict:
    today = today or date.today()
    edu = profile.get("education") or {}
    ptype = job.get("position_type")
    rules: list[dict] = []

    # ---- 学历 ----
    degree_text = job.get("degree_text")
    user_degree = edu.get("degree")
    if not degree_text:
        rules.append(
            _rule("R-DEG-4", "学历", "unknown", field="degree_text", value=None,
                  note="岗位卡片未提供学历要求")
        )
    elif "不限" in degree_text:
        rules.append(
            _rule("R-DEG-0", "学历", "pass", requirement=degree_text, user=user_degree,
                  field="degree_text", value=degree_text)
        )
    else:
        req_level = _degree_level_from_text(degree_text)
        user_level = DEGREE_LEVEL.get(user_degree or "")
        if req_level is None or user_level is None:
            rules.append(
                _rule("R-DEG-4", "学历", "unknown", requirement=degree_text, user=user_degree,
                      field="degree_text", value=degree_text, note="学历信息无法判定")
            )
        elif user_level >= req_level:
            rules.append(
                _rule("R-DEG-1", "学历", "pass", requirement=degree_text, user=user_degree,
                      field="degree_text", value=degree_text)
            )
        else:
            rules.append(
                _rule("R-DEG-2", "学历", "fail", requirement=degree_text, user=user_degree,
                      field="degree_text", value=degree_text,
                      note=f"岗位要求{DEGREE_LABEL.get(req_level, degree_text)}，你的学历是{user_degree}")
            )

    # ---- 专业 ----
    result, matched, note = _major_matches(job, profile)
    rules.append(
        _rule("R-MAJ", "专业", result, requirement=job.get("major_text"), user=edu.get("major"),
              field="major_text", value=job.get("major_text"), note=note or matched or None)
    )

    # ---- 届别 ----
    job_year = job.get("grad_year")
    user_year = edu.get("graduation_year")
    if ptype == "社招":
        rules.append(
            _rule("R-GRAD-0", "届别", "pass", requirement="社招不限届别",
                  user=f"{user_year}届" if user_year else None,
                  field="position_type", value=ptype)
        )
    elif job_year and user_year:
        diff = abs(int(job_year) - int(user_year))
        if diff == 0:
            rules.append(
                _rule("R-GRAD-1", "届别", "pass", requirement=f"{job_year}届", user=f"{user_year}届",
                      field="grad_year", value=str(job_year))
            )
        elif diff == 1:
            rules.append(
                _rule("R-GRAD-2", "届别", "unknown", requirement=f"{job_year}届", user=f"{user_year}届",
                      field="grad_year", value=str(job_year),
                      note="相差一届，是否在择业期内需核对原公告")
            )
        else:
            rules.append(
                _rule("R-GRAD-3", "届别", "fail", requirement=f"{job_year}届", user=f"{user_year}届",
                      field="grad_year", value=str(job_year))
            )
    else:
        rules.append(
            _rule("R-GRAD-4", "届别", "unknown", requirement=f"{job_year}届" if job_year else None,
                  user=f"{user_year}届" if user_year else None,
                  field="grad_year", value=str(job_year) if job_year else None,
                  note="岗位或画像缺少届别信息")
        )

    # ---- 招聘类型（含应届身份判定）----
    status = edu.get("status")
    work_years = profile.get("work_years")  # None = 未填写，0 = 明确无经验
    fresh = freshness(profile, today)
    campus_ok = fresh["campus"]  # True / False / None

    if not ptype:
        rules.append(_rule("R-TYP-5", "招聘类型", "unknown", field="position_type", value=None))
    elif ptype == "校招":
        if campus_ok is True:
            rules.append(
                _rule("R-TYP-1", "招聘类型", "pass", requirement="校招", user=fresh["label"],
                      field="position_type", value=ptype)
            )
        elif campus_ok is False:
            rules.append(
                _rule("R-TYP-4b", "招聘类型", "fail", requirement="校招", user=fresh["label"],
                      field="position_type", value=ptype,
                      note=fresh["note"])
            )
        else:
            rules.append(
                _rule("R-TYP-2", "招聘类型", "unknown", requirement="校招", user=fresh["label"],
                      field="position_type", value=ptype, note=fresh["note"])
            )
    elif ptype == "实习":
        if fresh["category"] == "在读":
            rules.append(
                _rule("R-TYP-3", "招聘类型", "pass", requirement="实习", user="在读",
                      field="position_type", value=ptype)
            )
        elif campus_ok is False:
            rules.append(
                _rule("R-TYP-4c", "招聘类型", "fail", requirement="实习", user=fresh["label"],
                      field="position_type", value=ptype,
                      note=fresh["note"] + "；实习岗位要求在校生")
            )
        else:
            rules.append(
                _rule("R-TYP-3", "招聘类型", "unknown", requirement="实习", user=fresh["label"],
                      field="position_type", value=ptype, note="实习岗位通常要求在校生，需核对身份")
            )
    elif ptype == "社招":
        if fresh["category"] in ("在读", "应届"):
            rules.append(
                _rule("R-TYP-4", "招聘类型", "fail", requirement="社招", user=fresh["label"],
                      field="position_type", value=ptype, note="在校生/应届身份不符合社招岗位")
            )
        elif work_years is None:
            rules.append(
                _rule("R-TYP-4d", "招聘类型", "unknown", requirement="社招", user="未填写工作年限",
                      field="position_type", value=ptype,
                      note="社招岗位通常要求工作经验，需核对原公告")
            )
        elif float(work_years) > 0:
            rules.append(
                _rule("R-TYP-1b", "招聘类型", "pass", requirement="社招", user=f"{work_years} 年经验",
                      field="position_type", value=ptype)
            )
        else:
            rules.append(
                _rule("R-TYP-4", "招聘类型", "fail", requirement="社招", user="无全职经验",
                      field="position_type", value=ptype, note="社招岗位要求工作经验")
            )
    else:
        rules.append(
            _rule("R-TYP-5", "招聘类型", "unknown", requirement=ptype,
                  field="position_type", value=ptype)
        )

    # ---- 截止时间 ----
    deadline = _parse_date(job.get("deadline_at"))
    days_left = (deadline - today).days if deadline else None
    if deadline is None:
        rules.append(
            _rule("R-DDL-3", "截止", "unknown", requirement=job.get("deadline_text"),
                  field="deadline_text", value=job.get("deadline_text"),
                  note="无固定截止日期，需以原公告为准")
        )
    elif days_left < 0:
        rules.append(
            _rule("R-DDL-1", "截止", "fail", requirement=str(deadline), user="已过期",
                  field="deadline_at", value=str(deadline), note=f"已截止 {-days_left} 天")
        )
    else:
        rules.append(
            _rule("R-DDL-2", "截止", "pass", requirement=str(deadline), user="未截止",
                  field="deadline_at", value=str(deadline),
                  extra={"days_left": days_left, "urgent": days_left <= 3})
        )

    # ---- 聚合 ----
    results = [r["result"] for r in rules]
    if "fail" in results:
        verdict = "ineligible"
    elif "unknown" in results:
        verdict = "needs_review"
    else:
        verdict = "eligible"

    blockers = [r for r in rules if r["result"] == "fail"]
    unknowns = [r["dimension"] for r in rules if r["result"] == "unknown"]

    if verdict == "eligible":
        summary = "岗位卡片上的硬性条件均满足"
    elif verdict == "ineligible":
        summary = "不满足：" + "；".join(
            f"{r['dimension']}（{r.get('requirement')}）" for r in blockers
        )
    else:
        summary = "有 " + "、".join(unknowns) + " 项无法从岗位卡片确认"

    return {
        "job_id": job.get("id"),
        "verdict": verdict,
        "verdict_label": VERDICT_LABEL[verdict],
        "summary": summary,
        "rules": rules,
        "blockers": [r["dimension"] for r in blockers],
        "unknowns": unknowns,
        "caveats": CAVEATS,
        "freshness": fresh,
        "days_left": days_left,
        "source_url": job.get("detail_url"),
        "evidence_fetched_at": job.get("last_seen_at"),
        "engine": "rules-v1",
    }

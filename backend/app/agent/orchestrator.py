"""对话编排：意图识别 -> 工具调用（规则）-> 生成（模型或模板）-> 引用附加。

引用不交给模型生成，而是由工具结果里的岗位字段直接构造，
因此"每条岗位事实都有依据"是结构性保证，而不是提示词承诺。
"""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

from ..db import row_to_job
from ..services import eligibility, llm, search
from ..services import major as major_catalog

PROMPT_PATH = Path(__file__).resolve().parent / "prompts" / "answer.md"

CAVEAT_LINE = "岗位卡片未提供党员、四六级、年龄、院校、生源地等要求，请以原公告为准。"

DEGREE_WORDS = ["博士", "硕士", "本科", "大专", "专科"]
CITY_WORDS = [
    "北京", "上海", "天津", "重庆", "成都", "广州", "深圳", "杭州", "南京", "武汉",
    "西安", "长沙", "郑州", "济南", "青岛", "合肥", "福州", "厦门", "南昌", "沈阳",
    "大连", "长春", "哈尔滨", "石家庄", "太原", "呼和浩特", "南宁", "海口", "贵阳",
    "昆明", "兰州", "西宁", "银川", "乌鲁木齐", "拉萨", "苏州", "无锡", "宁波", "东莞",
    "佛山", "珠海", "绵阳", "株洲", "洛阳", "烟台",
]


def profile_hints(message: str) -> dict:
    """从对话里抽取画像线索（只抽明确写出的，不推断）。"""
    patch: dict = {}
    edu: dict = {}

    m = re.search(r"(20\d{2})\s*届", message)
    if m:
        edu["graduation_year"] = int(m.group(1))
    else:
        m2 = re.search(r"(?<!\d)(\d{2})\s*届", message)
        if m2:
            edu["graduation_year"] = 2000 + int(m2.group(1))

    for word in DEGREE_WORDS:
        if word in message:
            edu["degree"] = "大专" if word in ("大专", "专科") else word
            break

    majors = [name for name in major_catalog._catalog()["majors"] if name in message]
    aliases = [a for a in major_catalog.ALIASES if a in message]
    if majors or aliases:
        best = max(majors, key=len) if majors else major_catalog.ALIASES[max(aliases, key=len)]
        edu["major"] = best
        info = major_catalog.lookup(best) or {}
        if info.get("category"):
            edu["major_category"] = info["category"]

    if "在读" in message:
        edu["status"] = "在读"
    elif "应届" in message:
        edu["status"] = "应届"
    elif "择业期" in message:
        edu["status"] = "择业期"
    elif edu.get("graduation_year", 0) >= 2026:
        # 明确说了 2027 届这类未来届别，按在读处理（仅用于校招/实习判定）
        edu["status"] = "在读"

    if edu:
        patch["education"] = edu

    cities = [c for c in CITY_WORDS if c in message]
    if cities:
        patch["preferences"] = {"cities": cities[:2]}

    return patch


def merge_profile(profile: dict, patch: dict) -> dict:
    out = json.loads(json.dumps(profile or {}))
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key].update(value)
        else:
            out[key] = value
    return out


def describe_hints(patch: dict) -> str:
    parts = []
    edu = patch.get("education") or {}
    if edu.get("degree"):
        parts.append(f"{edu['degree']}")
    if edu.get("major"):
        parts.append(edu["major"])
    if edu.get("graduation_year"):
        parts.append(f"{edu['graduation_year']}届")
    if edu.get("status"):
        parts.append(edu["status"])
    cities = (patch.get("preferences") or {}).get("cities") or []
    if cities:
        parts.append("意向城市 " + "、".join(cities))
    return " · ".join(parts)


def route(message: str) -> str:
    text = message or ""
    if re.search(r"(能不能报|能报吗|可以报吗|报得上吗|符合条件|资格够|条件够)", text):
        return "eligibility"
    if re.search(r"(这周|本周|截止|快到期|ddl)", text, re.IGNORECASE):
        return "deadline"
    if re.search(r"(对比|比较|选哪个|哪个好)", text):
        return "compare"
    if re.search(r"(改简历|润色|优化简历|改写)", text):
        return "rewrite"
    if re.search(r"(推荐|有什么岗|能报什么|适合|找岗位|岗位)", text):
        return "recommend"
    return "general"


def _profile_summary(profile: dict) -> str:
    edu = profile.get("education") or {}
    parts = []
    if edu.get("degree"):
        parts.append(edu["degree"])
    if edu.get("major"):
        parts.append(edu["major"])
    if edu.get("graduation_year"):
        parts.append(f"{edu['graduation_year']}届")
    if edu.get("status"):
        parts.append(edu["status"])
    if profile.get("politics"):
        parts.append(profile["politics"])
    lang = profile.get("language") or {}
    if lang.get("cet4") or lang.get("cet6"):
        parts.append(f"四级{lang.get('cet4') or '未填'}/六级{lang.get('cet6') or '未填'}")
    prefs = (profile.get("preferences") or {}).get("cities") or []
    if prefs:
        parts.append("意向城市：" + "、".join(prefs))
    return "；".join(parts) if parts else "画像未填写"


def find_jobs(conn: sqlite3.Connection, message: str, limit: int = 3) -> list[dict]:
    tokens = re.findall(r"[一-龥A-Za-z0-9]{2,20}", message)
    stop = {"我能", "不能", "这个", "岗位", "公司", "帮我", "看看", "可以", "报名", "能报", "吗", "的"}
    tokens = [t for t in tokens if t not in stop][:6]
    found: dict[str, dict] = {}
    for token in tokens:
        like = f"%{token}%"
        rows = conn.execute(
            "SELECT * FROM jobs WHERE title LIKE ? OR company LIKE ? LIMIT ?",
            (like, like, limit),
        ).fetchall()
        for row in rows:
            job = row_to_job(row)
            found[job["id"]] = job
    return list(found.values())[:limit]


def _job_facts(job: dict, verdict: dict | None = None) -> dict:
    facts = {
        "id": job["id"],
        "岗位": job.get("title"),
        "单位": job.get("company"),
        "单位性质": job.get("company_nature"),
        "学历": job.get("degree_text"),
        "专业": job.get("major_text"),
        "届别": f"{job['grad_year']}届" if job.get("grad_year") else None,
        "类型": job.get("position_type"),
        "地点": job.get("location_text") or job.get("city"),
        "截止": job.get("deadline_text"),
        "来源": job.get("source_badge"),
        "原链接": job.get("detail_url"),
        "抓取时间": job.get("last_seen_at"),
    }
    if verdict:
        facts["资格判定"] = {
            "结论": verdict["verdict_label"],
            "依据": [
                {
                    "维度": r["dimension"],
                    "结果": r["result"],
                    "要求": r.get("requirement"),
                    "你的情况": r.get("user"),
                    "说明": r.get("note"),
                }
                for r in verdict["rules"]
            ],
            "需核对": verdict["caveats"],
        }
    return {k: v for k, v in facts.items() if v not in (None, "", [])}


def build_citations(jobs: list[dict], verdicts: dict[str, dict]) -> list[dict]:
    citations = []
    for job in jobs:
        for field, label in (
            ("title", "岗位名称"), ("company", "招聘单位"), ("degree_text", "学历要求"),
            ("major_text", "专业要求"), ("position_type", "招聘类型"), ("city", "工作地点"),
            ("deadline_text", "截止日期"),
        ):
            value = job.get(field)
            if value:
                citations.append(
                    {
                        "job_id": job["id"],
                        "field": field,
                        "field_label": label,
                        "value": value,
                        "source_url": job.get("detail_url"),
                        "fetched_at": job.get("last_seen_at"),
                    }
                )
    return citations


def prepare(conn: sqlite3.Connection, message: str, profile: dict) -> dict:
    intent = route(message)
    fresh = eligibility.freshness(profile)
    context: dict = {
        "intent": intent,
        "jobs": [],
        "verdicts": {},
        "scoring": {},
        "note": None,
        "freshness": fresh,
        "fresh_note": fresh["note"] if fresh["category"] in ("往届", "择业期") else None,
    }

    if intent == "eligibility":
        found = find_jobs(conn, message, limit=1)
        if not found:
            context["note"] = "没有找到你提到的岗位，请给出岗位名称或公司名。"
        else:
            job = found[0]
            verdict = eligibility.evaluate(job, profile)
            context["jobs"] = [job]
            context["verdicts"][job["id"]] = verdict

    elif intent == "compare":
        found = find_jobs(conn, message, limit=3)
        for job in found:
            context["jobs"].append(job)
            context["verdicts"][job["id"]] = eligibility.evaluate(job, profile)
        if len(found) < 2:
            context["note"] = "至少需要两个岗位才能对比，请补充岗位名称。"

    elif intent == "deadline":
        result = search.recommend(conn, profile, limit=8, deadline_days=7)
        for item in result["items"]:
            context["jobs"].append(item["job"])
            context["verdicts"][item["job"]["id"]] = item["eligibility"]
            context["scoring"][item["job"]["id"]] = item["scoring"]
        if not context["jobs"]:
            context["note"] = "未来 7 天没有符合你画像且仍在报名的岗位。"

    elif intent == "recommend":
        result = search.recommend(conn, profile, limit=6)
        for item in result["items"]:
            context["jobs"].append(item["job"])
            context["verdicts"][item["job"]["id"]] = item["eligibility"]
            context["scoring"][item["job"]["id"]] = item["scoring"]
        if not context["jobs"]:
            context["note"] = "当前岗位库里没有与你画像匹配的岗位，可以放宽城市或届别再试。"
        elif "暂无可报岗位" in (result.get("note") or ""):
            context["note"] = result["note"]

    elif intent == "rewrite":
        context["note"] = "简历改写请到「画像」页，选择岗位后生成建议；系统会拦截新增事实。"

    return context


def facts_payload(context: dict, profile: dict) -> str:
    fresh = context.get("freshness") or {}
    payload = {
        "用户画像": _profile_summary(profile),
        "应届身份": (
            f"{fresh.get('label')}（{fresh.get('note')}）" if fresh.get("label") else None
        ),
        "岗位事实": [
            _job_facts(job, context["verdicts"].get(job["id"]))
            for job in context["jobs"]
        ],
        "系统提示": context.get("note"),
    }
    return json.dumps(payload, ensure_ascii=False, indent=1)


def messages_for(context: dict, profile: dict, history: list[dict]) -> list[dict]:
    system = PROMPT_PATH.read_text(encoding="utf-8").format(
        facts=facts_payload(context, profile)
    )
    msgs = [{"role": "system", "content": system}]
    for item in history[-8:]:
        if item["role"] in ("user", "assistant"):
            msgs.append({"role": item["role"], "content": item["content"]})
    return msgs


def citations_for(context: dict) -> list[dict]:
    return build_citations(context["jobs"], context["verdicts"])


def fallback_answer(context: dict, profile: dict) -> str:
    """没有模型 key 时的规则化回答，保证产品可用且不编造。"""
    intent = context["intent"]
    jobs = context["jobs"]
    note = context.get("note")

    if intent == "general" or (not jobs and note):
        return (
            "我可以帮你做三件事：\n"
            "1. 根据你的画像推荐**真正能报名**的央国企校招/实习；\n"
            "2. 对某个岗位逐条核对学历、专业、届别、招聘类型和截止时间；\n"
            "3. 上传简历后基于你的真实经历匹配岗位。\n\n"
            + (note or "先告诉我你的学历、专业、毕业年份和意向城市，或直接在「画像」页填写。")
        )

    if intent == "eligibility" and jobs:
        job = jobs[0]
        verdict = context["verdicts"][job["id"]]
        lines = [f"**{job['title']}**（{job['company']}）：{verdict['verdict_label']}"]
        fresh = context.get("freshness") or {}
        if fresh.get("category") == "往届":
            lines.append(f"注意：{fresh['note']}")
        for rule in verdict["rules"]:
            mark = {"pass": "✓", "fail": "✗", "unknown": "?"}[rule["result"]]
            requirement = rule.get("requirement") or "—"
            user = rule.get("user") or "—"
            lines.append(f"- {mark} {rule['dimension']}：要求 {requirement}，你的情况 {user}")
            if rule.get("note"):
                lines.append(f"  - {rule['note']}")
        lines.append(f"\n{CAVEAT_LINE}")
        lines.append(f"原链接：{job.get('detail_url')}")
        return "\n".join(lines)

    if intent in ("recommend", "deadline") and jobs:
        title = "未来 7 天可报的岗位" if intent == "deadline" else "根据你的画像，优先看下面这些"
        lines = [f"**{title}**（共 {len(jobs)} 个，明细见下方卡片）"]
        fresh = context.get("freshness") or {}
        if fresh.get("category") in ("往届", "择业期"):
            lines.append(f"**应届身份：{fresh['label']}**。{fresh['note']}")
        review = sum(1 for j in jobs if context["verdicts"][j["id"]]["verdict"] == "needs_review")
        if review:
            lines.append(
                f"其中 {review} 个是「待确认」——通常是岗位卡片没写届别或专业，"
                "点进详情可以看到逐条依据，也可以直接核对原公告。"
            )
        lines.append(f"\n{CAVEAT_LINE}")
        return "\n".join(lines)

    if intent == "compare" and len(jobs) >= 2:
        lines = ["**岗位对比**"]
        for job in jobs:
            verdict = context["verdicts"][job["id"]]
            lines.append(
                f"- {job['title']}｜{job.get('city') or '—'}｜{job.get('degree_text') or '学历未写'}"
                f"｜{job.get('deadline_text') or '截止未写'}｜{verdict['verdict_label']}"
            )
        lines.append(f"\n{CAVEAT_LINE}")
        return "\n".join(lines)

    if intent == "rewrite":
        return (
            "简历改写会逐句对照原文：只允许重排表达，出现原文没有的数字、单位、学历或证书会被拦截。\n"
            "请到「画像」页上传简历并选择一个目标岗位。"
        )

    return "我暂时没有找到可用的岗位信息。可以换个岗位名、城市或放宽届别再试试。"

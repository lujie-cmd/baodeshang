"""简历解析：格式分派 -> 文本 -> 确定性字段 -> 可选 LLM 补全。"""

from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path

from ..parse import dispatch
from ..parse.office import ParseError
from . import llm, major

SKILL_WORDS = [
    "Python", "Java", "C++", "Go", "JavaScript", "TypeScript", "SQL", "MySQL",
    "PostgreSQL", "Redis", "Linux", "Docker", "Kubernetes", "Git", "Spark",
    "Hadoop", "Flink", "PyTorch", "TensorFlow", "LangChain", "LangGraph", "RAG",
    "FastAPI", "Django", "Spring", "Vue", "React", "Excel", "PowerBI", "Tableau",
]

PHONE_RE = re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")
YEAR_RE = re.compile(r"(20\d{2})\s*届")
GRAD_RE = re.compile(r"预计\s*(20\d{2})\s*年.{0,4}毕业")
CET4_RE = re.compile(
    r"(?:CET[- ]?4|四级|大学英语四级)[^\d\n]{0,10}(?:成绩|分数|得分)?\s*[:：]?\s*(\d{3})(?!\d)"
)
CET6_RE = re.compile(
    r"(?:CET[- ]?6|六级|大学英语六级)[^\d\n]{0,10}(?:成绩|分数|得分)?\s*[:：]?\s*(\d{3})(?!\d)"
)
NAME_RE = re.compile(r"姓\s*名\s*[:：]\s*([一-龥]{2,4})")
SCHOOL_RE = re.compile(r"([一-龥]{2,20}(?:大学|学院|职业技术学院))")

LLM_PROMPT = """你是中文简历信息抽取器。只输出 JSON，不要任何解释。

输出结构：
{
  "basic": {"name": null, "phone": null, "email": null, "city": null},
  "education": {"school": null, "major": null, "degree": null,
                "graduation_year": null, "status": null},
  "politics": null,
  "language": {"cet4": null, "cet6": null},
  "skills": [],
  "certificates": [],
  "confidence": {"education": "low", "politics": "low", "language": "low"}
}

规则：
1. 只抽取原文明确出现的信息，无法确定填 null，禁止推断。
2. degree 只能是 大专/本科/硕士/博士 之一。
3. status 只能是 在读/应届/择业期/已毕业 之一，看不出来填 null。
4. gift 分数只取原文数字；没写分数填 null。
5. graduation_year 是四位年份整数。
"""


def _cet_score(match) -> int | None:
    if not match:
        return None
    value = int(match.group(1))
    return value if 300 <= value <= 710 else None


def _first_major(text: str) -> str | None:
    best = None
    for name in major._catalog()["majors"]:
        if name and name in text and (best is None or len(name) > len(best)):
            best = name
    return best


def extract_fields(text: str) -> dict:
    text = text or ""
    phone = PHONE_RE.search(text)
    email = EMAIL_RE.search(text)
    name = NAME_RE.search(text)
    school = SCHOOL_RE.search(text)

    year = None
    m = YEAR_RE.search(text) or GRAD_RE.search(text)
    if m:
        year = int(m.group(1))

    degree = None
    for label in ("博士", "硕士", "本科", "大专", "专科"):
        if label in text:
            degree = "大专" if label in ("大专", "专科") else label
            break

    politics = None
    for label in ("中共预备党员", "中共党员", "预备党员", "党员", "共青团员", "团员", "群众"):
        if label in text:
            politics = {"预备党员": "中共预备党员", "党员": "中共党员", "团员": "共青团员"}.get(label, label)
            break

    cet4 = CET4_RE.search(text)
    cet6 = CET6_RE.search(text)

    status = None
    if "择业期" in text:
        status = "择业期"
    elif "应届" in text:
        status = "应届"
    elif "在读" in text:
        status = "在读"

    skills = [s for s in SKILL_WORDS if s.lower() in text.lower()]

    education = {
        "school": school.group(1) if school else None,
        "major": _first_major(text),
        "degree": degree,
        "graduation_year": year or (lambda g: int(g) if g else None)(_guess_grad_year(text)),
        "status": status,
    }

    confidence = {
        "phone": "high" if phone else "low",
        "email": "high" if email else "low",
        "education": "medium" if (education["school"] or education["major"] or degree) else "low",
        "politics": "medium" if politics else "low",
        "language": "high" if (cet4 or cet6) else "low",
    }

    return {
        "basic": {
            "name": name.group(1) if name else None,
            "phone": phone.group(0) if phone else None,
            "email": email.group(0) if email else None,
            "city": None,
        },
        "education": education,
        "politics": politics,
        "language": {
            "cet4": _cet_score(cet4),
            "cet6": _cet_score(cet6),
        },
        "skills": skills,
        "certificates": [],
        "work_years": _work_years(text),
        "confidence": confidence,
    }


def _work_years(text: str) -> float | None:
    """估算工作年限：工作经历段落内最早开始到最晚结束的跨度。"""
    lines = text.splitlines()
    start_index = None
    for index, line in enumerate(lines):
        if any(k in line for k in ("工作经历", "工作经验", "职业经历")):
            start_index = index
            break
    if start_index is None:
        return None

    ranges = []
    for line in lines[start_index + 1 : start_index + 30]:
        if any(k in line for k in ("项目经历", "教育经历", "教育背景", "技能", "证书")):
            break
        for match in re.finditer(
            r"(20\d{2})[./-](\d{1,2})\s*[-–—至]\s*(20\d{2})[./-](\d{1,2})", line
        ):
            ranges.append(
                (
                    (int(match.group(1)), int(match.group(2))),
                    (int(match.group(3)), int(match.group(4))),
                )
            )
    if not ranges:
        return None

    start = min(r[0] for r in ranges)
    end = max(r[1] for r in ranges)
    months = (end[0] - start[0]) * 12 + (end[1] - start[1])
    if months <= 0:
        return None
    return round(months / 12, 1)


def _guess_grad_year(text: str) -> str | None:
    """只在教育经历附近找起止日期，避免把工作经历的结束年份当成毕业年份。"""
    lines = text.splitlines()
    for index, line in enumerate(lines):
        if not any(k in line for k in ("大学", "学院", "教育经历", "教育背景")):
            continue
        for offset in range(0, 5):
            if index + offset >= len(lines):
                break
            match = re.search(
                r"(20\d{2})[./-]\d{1,2}\s*[-–—至]\s*(20\d{2})[./-]\d{1,2}",
                lines[index + offset],
            )
            if match:
                return match.group(2)
    return None


def _merge(base: dict, extra: dict) -> dict:
    """确定性字段优先；LLM 只补空值。"""
    out = json.loads(json.dumps(base))
    for section, value in extra.items():
        if section == "confidence":
            continue
        if isinstance(value, dict) and isinstance(out.get(section), dict):
            for key, v in value.items():
                if out[section].get(key) in (None, "", []) and v not in (None, "", []):
                    out[section][key] = v
        elif isinstance(value, list) and isinstance(out.get(section), list):
            for v in value:
                if v and v not in out[section]:
                    out[section].append(v)
        elif out.get(section) in (None, "", []) and value not in (None, "", []):
            out[section] = value
    return out


async def parse_file(path: Path, *, use_llm: bool = True) -> dict:
    extracted = dispatch.extract(path)
    text = extracted.get("text") or ""
    warnings = list(extracted.get("warnings") or [])
    fields = extract_fields(text)

    if use_llm and text and llm.available():
        try:
            refined = await llm.complete_json(
                [
                    {"role": "system", "content": LLM_PROMPT},
                    {"role": "user", "content": text[:8000]},
                ]
            )
            fields = _merge(fields, refined)
        except llm.LLMError as exc:
            warnings.append(f"模型补全失败，使用规则解析：{exc}")

    return {
        "text": text,
        "text_preview": text[:600],
        "method": extracted.get("method"),
        "warnings": warnings,
        "extract": fields,
        "ocr_available": _ocr_status(),
    }


def _ocr_status() -> bool:
    from ..parse import image

    return image.available()


def to_profile(extract: dict) -> dict:
    edu = extract.get("education") or {}
    major_name = edu.get("major")
    info = major.lookup(major_name) or {}
    return {
        "education": {
            "degree": edu.get("degree"),
            "school": edu.get("school"),
            "major": major_name,
            "major_category": info.get("category"),
            "graduation_year": edu.get("graduation_year"),
            "status": edu.get("status")
            or (
                "在读"
                if (edu.get("graduation_year") or 0) >= date.today().year
                else None
            ),
        },
        "politics": extract.get("politics"),
        "language": extract.get("language") or {},
        "skills": extract.get("skills") or [],
        "work_years": extract.get("work_years"),
        "preferences": {"cities": [], "natures": ["央企", "地方国企"]},
        "source": "upload",
        "updated_at": date.today().isoformat(),
    }

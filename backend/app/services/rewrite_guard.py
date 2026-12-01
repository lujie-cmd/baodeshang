"""简历改写的事实校验：只允许重排表达，不允许新增数字、单位、学历等事实。"""

from __future__ import annotations

import re

NUMBER_RE = re.compile(r"\d+(?:\.\d+)?%?")
ENTITY_RE = re.compile(
    r"[一-龥A-Za-z0-9（）()·]{2,30}?(?:有限公司|有限责任公司|集团|研究院|研究所|大学|学院|银行|医院)"
)
DEGREE_TERMS = ("博士", "硕士", "本科", "大专", "专科")
CERT_TERMS = ("六级", "四级", "CET-6", "CET-4", "党员", "预备党员")


def _numbers(text: str) -> set[str]:
    return {n.rstrip(".") for n in NUMBER_RE.findall(text or "")}


def _entities(text: str) -> set[str]:
    return {e.strip() for e in ENTITY_RE.findall(text or "")}


def check(original: str, rewritten: str) -> dict:
    original = original or ""
    rewritten = rewritten or ""

    orig_nums = _numbers(original)
    added_nums = [n for n in _numbers(rewritten) if n not in orig_nums]

    orig_entities = _entities(original)
    added_entities = [e for e in _entities(rewritten) if e not in orig_entities]

    added_degrees = [
        d for d in DEGREE_TERMS if d in rewritten and d not in original
    ]
    added_certs = [
        c for c in CERT_TERMS if c in rewritten and c not in original
    ]

    violations = []
    if added_nums:
        violations.append({"type": "new_number", "items": added_nums,
                           "message": "改写出原文没有的数字/指标"})
    if added_entities:
        violations.append({"type": "new_entity", "items": added_entities,
                           "message": "改写出原文没有的单位/学校"})
    if added_degrees:
        violations.append({"type": "new_degree", "items": added_degrees,
                           "message": "改写出原文没有的学历表述"})
    if added_certs:
        violations.append({"type": "new_certificate", "items": added_certs,
                           "message": "改写出原文没有的证书/政治面貌"})

    return {
        "ok": not violations,
        "violations": violations,
        "blocked": bool(violations),
        "numbers_in_original": sorted(orig_nums),
        "note": "只允许重排表达，不允许新增事实" if violations else "未发现新增事实",
    }

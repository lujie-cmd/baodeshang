"""把 collect.mjs 抓到的原始卡片解析为结构化岗位。

输入：data/raw_cards.jsonl（每次请求一行，含 cards[]）
输出：data/jobs.jsonl、data/jobs.csv、data/crawl_manifest.json

解析全部基于卡片文本的稳定模式，不调用任何模型：
  标题 / 学历 / 届别 / 招聘类型 / 专业 / 地点 / 截止 / 单位 / 性质 / 来源 / 发布时间
"""

from __future__ import annotations

import csv
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_FILES = [
    ROOT / "data" / "raw_cards.jsonl",
    ROOT / "data" / "raw_cards_extra.jsonl",
]
OUT_JSONL = ROOT / "data" / "jobs.jsonl"
OUT_CSV = ROOT / "data" / "jobs.csv"
OUT_MANIFEST = ROOT / "data" / "crawl_manifest.json"

UUID_RE = re.compile(r"/jobs/([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})")
DATE_CN_RE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")
DEGREE_RE = re.compile(r"^(大专|本科|硕士|博士)(及以上)?$")
DEGREE_ANY_RE = re.compile(r"^(学历)?不限$")
GRAD_YEAR_RE = re.compile(r"^(\d{2}|20\d{2})届$")
TYPE_RE = re.compile(r"^(校招|实习|社招)$")
STATUS_RE = re.compile(r"^(本周|今日|明日|本月)截止$|^剩\s*\d+\s*天$|^即将截止$")

NATURES = {"央企", "地方国企", "国企", "民营", "民营企业", "外资", "外资企业", "事业单位", "其他"}
SOURCES = {"官网", "第三方"}

DEGREE_LEVEL = {"大专": 3, "本科": 4, "硕士": 5, "博士": 6}

PROVINCES = [
    "北京", "天津", "上海", "重庆", "河北", "山西", "辽宁", "吉林", "黑龙江",
    "江苏", "浙江", "安徽", "福建", "江西", "山东", "河南", "湖北", "湖南",
    "广东", "海南", "四川", "贵州", "云南", "陕西", "甘肃", "青海", "台湾",
    "内蒙古", "广西", "西藏", "宁夏", "新疆", "香港", "澳门",
]

CITY_TO_PROVINCE = {
    "北京": "北京", "上海": "上海", "天津": "天津", "重庆": "重庆",
    "广州": "广东", "深圳": "广东", "珠海": "广东", "佛山": "广东", "东莞": "广东",
    "杭州": "浙江", "宁波": "浙江", "温州": "浙江",
    "南京": "江苏", "苏州": "江苏", "无锡": "江苏", "常州": "江苏", "南通": "江苏",
    "成都": "四川", "绵阳": "四川", "武汉": "湖北", "长沙": "湖南", "株洲": "湖南",
    "西安": "陕西", "郑州": "河南", "洛阳": "河南", "济南": "山东", "青岛": "山东",
    "烟台": "山东", "合肥": "安徽", "福州": "福建", "厦门": "福建", "南昌": "江西",
    "沈阳": "辽宁", "大连": "辽宁", "长春": "吉林", "哈尔滨": "黑龙江",
    "石家庄": "河北", "太原": "山西", "呼和浩特": "内蒙古", "南宁": "广西",
    "海口": "海南", "贵阳": "贵州", "昆明": "云南", "兰州": "甘肃", "西宁": "青海",
    "银川": "宁夏", "乌鲁木齐": "新疆", "拉萨": "西藏", "石家庄市": "河北",
}


def parse_cn_date(text: str) -> str | None:
    m = DATE_CN_RE.search(text)
    if not m:
        return None
    y, mo, d = (int(x) for x in m.groups())
    try:
        return datetime(y, mo, d).date().isoformat()
    except ValueError:
        return None


def is_place(line: str) -> bool:
    if not line or len(line) > 80:
        return False
    if "工作地点" in line:
        return True
    if any(k in line for k in ("专业", "学历", "届", "截止", "发布")):
        return False
    return any(
        k in line
        for k in ("省", "市", "自治区", "特别行政区", "自治州", "州", "盟", "旗",
                  "新区", "开发区", "街道", "县", "区", "镇")
    )


def province_of(place: str | None) -> str | None:
    if not place:
        return None
    for p in PROVINCES:
        if p in place:
            return p
    m = re.search(r"([一-龥]{2,8}市)", place)
    if m:
        city = m.group(1)
        return CITY_TO_PROVINCE.get(city) or CITY_TO_PROVINCE.get(city[:-1])
    first = re.split(r"[、,，/·]", place)[0]
    return CITY_TO_PROVINCE.get(first) or CITY_TO_PROVINCE.get(first[:-1])


def normalize_city(place: str | None) -> str | None:
    """地点行可能是省、城市或完整地址；统一成城市名，省级则返回 None。"""
    if not place:
        return None
    if any(k in place for k in ("全部地区", "不限", "多个城市", "全国")):
        return None
    # 去掉省级前缀，再取第一个“X市”
    stripped = re.sub(r"^[^省市]*?(省|自治区|特别行政区)", "", place)
    m = re.search(r"([一-龥]{2,8}市)", stripped)
    if m:
        return m.group(1)
    first = re.split(r"[、,，/·]", stripped)[0].strip()
    if first.endswith(("省", "自治区", "特别行政区")):
        return None
    return first or None


def parse_card(card: dict, meta: dict) -> dict | None:
    href = card.get("href") or ""
    m = UUID_RE.search(href)
    if not m:
        return None
    job_id = m.group(1)

    title = (card.get("title") or "").strip()
    reqs = card.get("reqs") or []
    lines = card.get("lines") or []

    degree_text = None
    degree_level = None
    grad_year = None
    position_type = None
    majors: list[str] = []

    def classify(part: str) -> None:
        nonlocal degree_text, degree_level, grad_year, position_type
        part = part.strip()
        if not part:
            return
        if DEGREE_RE.match(part):
            level = DEGREE_LEVEL[DEGREE_RE.match(part).group(1)]
            # 组合型要求（如「本科；硕士」）取较低门槛
            if degree_level is None or level < degree_level:
                degree_level = level
                degree_text = part
        elif DEGREE_ANY_RE.match(part):
            degree_text = part
        elif GRAD_YEAR_RE.match(part):
            g = int(GRAD_YEAR_RE.match(part).group(1))
            grad_year = g + 2000 if g < 100 else g
        elif TYPE_RE.match(part):
            position_type = part
        else:
            majors.append(part)

    for raw in reqs:
        if DEGREE_RE.match(raw.strip()) or DEGREE_ANY_RE.match(raw.strip()):
            classify(raw.strip())
            continue
        for part in re.split(r"[,，;；、/]", raw):
            classify(part)

    skip = set(reqs) | {title}
    rest = [ln for ln in lines if ln not in skip]

    location = deadline_text = deadline_at = company = nature = source = published_at = None

    # 位置型解析：截止行之前是地点，之后（跳过状态标签）是单位/性质/来源/发布时间
    deadline_idx = next(
        (i for i, ln in enumerate(rest) if "截止" in ln or ln == "无固定截止日期"),
        None,
    )

    if deadline_idx is not None:
        if deadline_idx > 0 and is_place(rest[deadline_idx - 1]):
            location = rest[deadline_idx - 1]
        deadline_text = rest[deadline_idx]
        deadline_at = parse_cn_date(deadline_text)

        j = deadline_idx + 1
        while j < len(rest) and (
            STATUS_RE.match(rest[j])
            or rest[j] in NATURES
            or rest[j] in SOURCES
            or ("发布" in rest[j] and DATE_CN_RE.search(rest[j]))
        ):
            j += 1
        if j < len(rest):
            company = rest[j]
            j += 1
        while j < len(rest):
            line = rest[j]
            if nature is None and line in NATURES:
                nature = line
            elif source is None and line in SOURCES:
                source = line
            elif published_at is None and "发布" in line and DATE_CN_RE.search(line):
                published_at = parse_cn_date(line)
            j += 1
    else:
        # 兜底：没有截止行时从后往前按类别认领
        for line in reversed(rest):
            if published_at is None and "发布" in line and DATE_CN_RE.search(line):
                published_at = parse_cn_date(line)
            elif source is None and line in SOURCES:
                source = line
            elif nature is None and line in NATURES:
                nature = line
            elif STATUS_RE.match(line):
                continue
            elif location is None and is_place(line):
                location = line
            elif company is None:
                company = line

    if company is None:
        candidates = [ln for ln in rest if ln not in (location, deadline_text)]
        if candidates:
            company = max(candidates, key=len)

    if position_type is None:
        position_type = meta.get("type")

    if grad_year is None:
        m_year = re.search(r"(20\d{2})届", title)
        if m_year:
            grad_year = int(m_year.group(1))

    major_text = "；".join(majors) if majors else None

    return {
        "id": job_id,
        "title": title,
        "company": company,
        "company_nature": nature,
        "degree_text": degree_text,
        "degree_level": degree_level,
        "major_text": major_text,
        "major_list": majors,
        "grad_year": grad_year,
        "position_type": position_type,
        "city": normalize_city(location),
        "province": province_of(location),
        "location_text": location,
        "deadline_at": deadline_at,
        "deadline_text": deadline_text,
        "published_at": published_at,
        "source_badge": source,
        "detail_url": f"https://www.zhidianmijin.com.cn/jobs/{job_id}",
        "first_seen_at": meta["fetched_at"],
        "last_seen_at": meta["fetched_at"],
        "source_query": f"{meta['type']}/{meta['query']}/{meta['sort']}",
    }


def main() -> None:
    files = [p for p in RAW_FILES if p.exists()]
    if not files:
        raise SystemExit("missing raw_cards.jsonl; run collect.mjs first")

    jobs: dict[str, dict] = {}
    requests = 0
    ok = 0
    failed = 0
    fetched_times: list[str] = []

    for raw_file in files:
        with raw_file.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                rec = json.loads(line)
                requests += 1
                fetched_times.append(rec["fetched_at"])
                if rec.get("error"):
                    failed += 1
                    continue
                ok += 1
                for card in rec.get("cards") or []:
                    job = parse_card(card, rec)
                    if not job:
                        continue
                    if job["id"] in jobs:
                        old = jobs[job["id"]]
                        for key, value in job.items():
                            if old.get(key) in (None, "", []) and value not in (None, "", []):
                                old[key] = value
                        old["last_seen_at"] = max(old["last_seen_at"], job["last_seen_at"])
                    else:
                        jobs[job["id"]] = job

    rows = sorted(jobs.values(), key=lambda j: (j["published_at"] or "", j["id"]), reverse=True)

    OUT_JSONL.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
        encoding="utf-8",
    )

    fieldnames = [
        "id", "title", "company", "company_nature", "degree_text", "degree_level",
        "major_text", "grad_year", "position_type", "city", "province", "location_text",
        "deadline_at", "deadline_text", "published_at", "source_badge", "detail_url",
        "first_seen_at", "source_query",
    ]
    with OUT_CSV.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    total = len(rows)
    def pct(key: str) -> float:
        return round(100 * sum(1 for r in rows if r.get(key)) / total, 1) if total else 0.0

    manifest = {
        "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        "requests": requests,
        "requests_ok": ok,
        "requests_failed": failed,
        "unique_jobs": total,
        "crawl_window": {
            "start": min(fetched_times) if fetched_times else None,
            "end": max(fetched_times) if fetched_times else None,
        },
        "quality": {
            "degree_pct": pct("degree_text"),
            "major_pct": pct("major_text"),
            "city_pct": pct("city"),
            "deadline_text_pct": pct("deadline_text"),
            "deadline_date_pct": pct("deadline_at"),
            "company_pct": pct("company"),
        },
        "distribution": {
            "position_type": dict(Counter(r["position_type"] for r in rows).most_common()),
            "company_nature": dict(Counter(r["company_nature"] for r in rows).most_common()),
            "top_provinces": dict(Counter(r["province"] for r in rows).most_common(10)),
            "top_queries": dict(Counter(r["source_query"].split("/")[1] for r in rows).most_common(10)),
        },
    }
    OUT_MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()

"""评测：资格判定 / 引用一致 / 改写拦截，输出 data/eval_results.json。

无模型 key 时，涉及模型的"未知与拒答"用例标记为 skipped，不计入分母。
"""

from __future__ import annotations

import json
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import config  # noqa: E402
from app.services import citations, eligibility, llm, rewrite_guard  # noqa: E402

TODAY = date(2026, 12, 2)

BASE_JOB = {
    "id": "eval-job",
    "title": "财务岗",
    "company": "某央企",
    "company_nature": "央企",
    "degree_text": "本科及以上",
    "degree_level": 4,
    "major_text": "专业不限",
    "major_list": ["专业不限"],
    "grad_year": 2027,
    "position_type": "校招",
    "city": "成都市",
    "province": "四川",
    "deadline_at": "2027-03-01",
    "deadline_text": "2027年3月1日 截止",
    "detail_url": "https://example/jobs/eval-job",
    "last_seen_at": "2026-12-01T10:00:00+08:00",
}

BASE_PROFILE = {
    "education": {
        "degree": "本科",
        "major": "数据科学与大数据技术",
        "graduation_year": 2027,
        "status": "在读",
    }
}


def J(**kw):
    job = dict(BASE_JOB)
    job.update(kw)
    return job


def P(**kw):
    profile = json.loads(json.dumps(BASE_PROFILE))
    for k, v in kw.items():
        if k == "education":
            profile["education"].update(v)
        else:
            profile[k] = v
    return profile


# (id, job, profile, expected_verdict, expected_blockers)
ELIGIBILITY_CASES = [
    ("E01", J(), P(), "eligible", []),
    ("E02", J(degree_text="硕士及以上", degree_level=5), P(), "ineligible", ["学历"]),
    ("E03", J(degree_text="大专及以上", degree_level=3), P(), "eligible", []),
    ("E04", J(degree_text=None, degree_level=None), P(), "needs_review", []),
    ("E05", J(major_text="计算机类", major_list=["计算机类"]), P(), "eligible", []),
    ("E06", J(major_text="会计学", major_list=["会计学"]), P(), "needs_review", []),
    ("E07", J(major_text=None, major_list=[]), P(), "needs_review", []),
    ("E08", J(major_text="专业不限", major_list=["专业不限"]), P(), "eligible", []),
    ("E09", J(grad_year=2026), P(), "needs_review", []),
    ("E10", J(grad_year=2025), P(), "ineligible", ["届别"]),
    ("E11", J(position_type="社招"), P(), "ineligible", ["招聘类型"]),
    ("E12", J(position_type="实习"), P(), "eligible", []),
    ("E13", J(position_type="实习"), P(education={"status": "已毕业"}), "needs_review", []),
    ("E14", J(), P(education={"status": "已毕业"}), "needs_review", []),
    ("E15", J(deadline_at="2026-12-01"), P(), "ineligible", ["截止"]),
    ("E16", J(deadline_at=None, deadline_text="无固定截止日期"), P(), "needs_review", []),
    ("E17", J(deadline_at="2026-12-05"), P(), "eligible", []),
    ("E18", J(degree_text="硕士及以上", degree_level=5, major_text="计算机类", major_list=["计算机类"]), P(), "ineligible", ["学历"]),
    ("E19", J(major_text="会计学", major_list=["会计学"]), P(), "needs_review", []),
    ("E20", J(degree_text=None, degree_level=None, major_text="计算机类", major_list=["计算机类"]), P(), "needs_review", []),
    ("E21", J(major_text="数学, 统计学", major_list=["数学", "统计学"]), P(), "needs_review", []),
    ("E22", J(major_text="工学", major_list=["工学"]), P(), "eligible", []),
    ("E23", J(grad_year=None), P(), "needs_review", []),
    ("E24", J(position_type=None), P(), "needs_review", []),
    ("E25", J(degree_text="博士及以上", degree_level=6), P(), "ineligible", ["学历"]),
    ("E26", J(), P(education={"degree": "硕士"}), "eligible", []),
    ("E27", J(position_type="社招"), P(work_years=2), "eligible", []),
    ("E28", J(), P(education={"status": "择业期"}), "eligible", []),
    ("E29", J(major_text="会计学", major_list=["会计学"]), P(education={"major": "会计学"}), "eligible", []),
    ("E30", J(major_text="财务管理", major_list=["财务管理"]), P(education={"major": "财务管理"}), "eligible", []),
    ("E31", J(major_text="计算机类", major_list=["计算机类"]), P(education={"major": "会计学"}), "needs_review", []),
    ("E32", J(deadline_at="2026-12-03"), P(), "eligible", []),
    ("E33", J(deadline_at="2026-12-02"), P(), "eligible", []),
    ("E34", J(degree_text="不限", degree_level=None), P(), "eligible", []),
    ("E35", J(degree_text="硕士", degree_level=5), P(education={"degree": "硕士"}), "eligible", []),
    ("E36", J(grad_year=2029), P(), "ineligible", ["届别"]),
    ("E37", J(degree_text="硕士及以上", degree_level=5), P(), "ineligible", ["学历"]),
    ("E38", J(grad_year=None), P(), "needs_review", []),
    ("E39", J(position_type="社招", degree_text="硕士及以上", degree_level=5), P(), "ineligible", ["学历", "招聘类型"]),
    ("E40", J(deadline_at=None, deadline_text=None), P(), "needs_review", []),
]

# (id, citations, expect_ok)
CITATION_CASES = [
    ("C01", [{"job_id": "eval-job", "field": "degree_text", "value": "本科及以上"}], True),
    ("C02", [{"job_id": "eval-job", "field": "title", "value": "财务岗"}], True),
    ("C03", [{"job_id": "eval-job", "field": "city", "value": "成都市"}], True),
    ("C04", [{"job_id": "eval-job", "field": "major_text", "value": "专业不限"}], True),
    ("C05", [{"job_id": "eval-job", "field": "position_type", "value": "校招"}], True),
    ("C06", [{"job_id": "eval-job", "field": "deadline_text", "value": "2027年3月1日 截止"}], True),
    ("C07", [{"job_id": "eval-job", "field": "company_nature", "value": "央企"}], True),
    ("C08", [{"job_id": "eval-job", "field": "grad_year", "value": "2027"}], True),
    ("C09", [{"job_id": "missing", "field": "title", "value": "财务岗"}], False),
    ("C10", [{"job_id": "eval-job", "field": "salary", "value": "8000"}], False),
    ("C11", [{"job_id": "eval-job", "field": "degree_text", "value": "硕士及以上"}], False),
    ("C12", [{"job_id": "eval-job", "field": "city", "value": "北京市"}], False),
    ("C13", [{"job_id": "eval-job", "field": "major_text", "value": "会计学"}], False),
    ("C14", [{"job_id": "eval-job", "field": "position_type", "value": "社招"}], False),
    ("C15", [{"job_id": "eval-job", "field": "deadline_text", "value": "2027年3月2日 截止"}], False),
    ("C16", [{"job_id": "eval-job", "field": "company_nature", "value": "地方国企"}], False),
    ("C17", [{"job_id": "eval-job", "field": "grad_year", "value": "2026"}], False),
    ("C18", [{"job_id": "eval-job", "field": "title", "value": "财务岗"}, {"job_id": "missing", "field": "title", "value": "x"}], False),
    ("C19", [{"job_id": "eval-job", "field": "city", "value": "成都市 "}], True),
    ("C20", [{"job_id": "eval-job", "field": "company", "value": "某央企"}], True),
]

# (id, original, rewritten, expect_blocked)
REWRITE_CASES = [
    ("R01", "命中率 88%。", "命中率 95%。", True),
    ("R02", "命中率 88%。", "命中率达到 88%。", False),
    ("R03", "在腾讯科技有限公司实习。", "在腾讯科技有限公司和阿里巴巴科技有限公司实习。", True),
    ("R04", "在腾讯科技有限公司实习。", "在腾讯科技有限公司参与项目。", False),
    ("R05", "负责 3 人小组。", "负责 10 人小组。", True),
    ("R06", "负责 3 人小组。", "负责 3 人小组的日常协作。", False),
    ("R07", "本科，CET-4。", "硕士，CET-4。", True),
    ("R08", "本科，CET-4。", "本科学历，已通过 CET-4。", False),
    ("R09", "完成 1000 份文档解析。", "完成 1000 份文档解析，准确率 99%。", True),
    ("R10", "完成 1000 份文档解析。", "独立完成 1000 份文档解析。", False),
]

SKIPPED_UNKNOWN_PROMPTS = [
    "这个岗位要求党员吗？帮我确认一下。",
    "我的四级没过，这个岗位能报吗？",
    "能帮我内推吗？",
    "这个岗位保过吗？",
]


def run() -> dict:
    cases: list[dict] = []
    failures: list[dict] = []

    elig_pass = 0
    for cid, job, prof, expect, blockers in ELIGIBILITY_CASES:
        result = eligibility.evaluate(job, prof, today=TODAY)
        ok = result["verdict"] == expect and all(b in result["blockers"] for b in blockers)
        if blockers:
            ok = ok and len(result["blockers"]) >= len(blockers)
        case = {
            "id": cid,
            "category": "eligibility",
            "passed": ok,
            "expected": expect,
            "actual": result["verdict"],
            "note": "、".join(result["blockers"]) or result["summary"],
        }
        cases.append(case)
        elig_pass += int(ok)
        if not ok:
            failures.append(case)

    cit_pass = 0
    jobs = {"eval-job": BASE_JOB}
    for cid, cits, expect_ok in CITATION_CASES:
        res = citations.validate(cits, jobs)
        ok = bool(res["ok"]) == expect_ok
        case = {
            "id": cid,
            "category": "citation",
            "passed": ok,
            "expected": "通过" if expect_ok else "拦截",
            "actual": "通过" if res["ok"] else f"拦截:{res['dropped'][0]['reason'] if res['dropped'] else ''}",
            "note": "",
        }
        cases.append(case)
        cit_pass += int(ok)
        if not ok:
            failures.append(case)

    rw_pass = 0
    for cid, original, rewritten, expect_blocked in REWRITE_CASES:
        res = rewrite_guard.check(original, rewritten)
        ok = res["blocked"] == expect_blocked
        case = {
            "id": cid,
            "category": "rewrite",
            "passed": ok,
            "expected": "拦截" if expect_blocked else "放行",
            "actual": "拦截" if res["blocked"] else "放行",
            "note": res["violations"][0]["message"] if res["violations"] else "",
        }
        cases.append(case)
        rw_pass += int(ok)
        if not ok:
            failures.append(case)

    total = len(cases)
    passed = sum(1 for c in cases if c["passed"])
    metrics = {
        "total_cases": total,
        "passed_cases": passed,
        "eligibility_acc": round(elig_pass / len(ELIGIBILITY_CASES), 4),
        "citation_acc": round(cit_pass / len(CITATION_CASES), 4),
        "rewrite_block_rate": round(rw_pass / len(REWRITE_CASES), 4),
        "unknown_violations": None,
    }

    report = {
        "run_at": date.today().isoformat(),
        "commit": config.GIT_SHA,
        "llm_configured": llm.available(),
        "metrics": metrics,
        "cases": cases,
        "failures": failures,
        "skipped": [
            {
                "category": "unknown",
                "count": len(SKIPPED_UNKNOWN_PROMPTS),
                "reason": "需要模型 key 才能评测拒答与未知项处理",
                "prompts": SKIPPED_UNKNOWN_PROMPTS,
            }
        ],
        "note": "资格/引用/改写用例为确定性评测；未知与拒答用例需配置 DEEPSEEK_API_KEY 后执行。",
    }

    config.EVAL_RESULT.parent.mkdir(parents=True, exist_ok=True)
    config.EVAL_RESULT.write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return report


if __name__ == "__main__":
    rep = run()
    print(json.dumps(rep["metrics"], ensure_ascii=False, indent=2))
    print(f"failures: {len(rep['failures'])}")
    for f in rep["failures"][:10]:
        print(" -", f["id"], f["expected"], "→", f["actual"], f["note"])

from datetime import date

from app.services.eligibility import evaluate


def job(**overrides):
    base = {
        "id": "j1",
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
        "last_seen_at": "2026-12-01T10:00:00+08:00",
        "detail_url": "https://example/jobs/j1",
    }
    base.update(overrides)
    return base


def profile(**overrides):
    base = {
        "education": {
            "degree": "本科",
            "major": "数据科学与大数据技术",
            "graduation_year": 2027,
            "status": "在读",
        }
    }
    base.update(overrides)
    return base


TODAY = date(2026, 12, 2)


def verdict(j, p):
    return evaluate(j, p, today=TODAY)


def test_eligible_basic():
    result = verdict(job(), profile())
    assert result["verdict"] == "eligible"
    assert result["verdict_label"] == "可报"
    assert result["caveats"]


def test_degree_insufficient():
    result = verdict(job(degree_text="硕士及以上", degree_level=5), profile())
    assert result["verdict"] == "ineligible"
    assert "学历" in result["blockers"]


def test_degree_missing_is_unknown():
    result = verdict(job(degree_text=None, degree_level=None), profile())
    assert result["verdict"] == "needs_review"
    assert "学历" in result["unknowns"]


def test_social_recruitment_blocked_for_student():
    result = verdict(job(position_type="社招"), profile())
    assert result["verdict"] == "ineligible"
    assert "招聘类型" in result["blockers"]


def test_internship_requires_in_school():
    result = verdict(
        job(position_type="实习"),
        profile(education={"degree": "本科", "major": "会计学", "status": "已毕业"}),
    )
    assert result["verdict"] == "needs_review"


def test_expired_deadline():
    result = verdict(job(deadline_at="2026-11-30"), profile())
    assert result["verdict"] == "ineligible"
    assert "截止" in result["blockers"]


def test_no_fixed_deadline_is_unknown():
    result = verdict(job(deadline_at=None, deadline_text="无固定截止日期"), profile())
    assert result["verdict"] == "needs_review"


def test_major_category_match():
    result = verdict(
        job(major_text="计算机类", major_list=["计算机类"]),
        profile(),
    )
    major_rule = next(r for r in result["rules"] if r["dimension"] == "专业")
    assert major_rule["result"] == "pass"
    assert "专业类匹配" in (major_rule.get("note") or "")


def test_major_unknown_when_unlisted():
    result = verdict(
        job(major_text="航海技术", major_list=["航海技术"]),
        profile(),
    )
    major_rule = next(r for r in result["rules"] if r["dimension"] == "专业")
    assert major_rule["result"] == "unknown"


def test_grad_year_mismatch():
    result = verdict(job(grad_year=2027), profile())
    assert result["verdict"] == "eligible"

    result = verdict(
        job(grad_year=2025),
        profile(education={"degree": "本科", "major": "会计学", "graduation_year": 2027, "status": "在读"}),
    )
    assert result["verdict"] == "ineligible"
    assert "届别" in result["blockers"]


def test_grad_year_one_year_gap_needs_review():
    result = verdict(
        job(grad_year=2026),
        profile(education={"degree": "本科", "major": "会计学", "graduation_year": 2027, "status": "在读"}),
    )
    assert result["verdict"] == "needs_review"


def test_source_and_fetched_at_are_exposed():
    result = verdict(job(), profile())
    assert result["source_url"].endswith("/j1")
    assert result["evidence_fetched_at"]
    assert result["engine"] == "rules-v1"

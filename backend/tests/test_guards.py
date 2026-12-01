from app.services.citations import validate
from app.services.rewrite_guard import check
from app.services.scoring import score


JOBS = {
    "j1": {
        "id": "j1",
        "title": "财务岗",
        "company": "某央企",
        "degree_text": "本科及以上",
        "major_text": "会计学",
        "city": "成都市",
        "deadline_text": "2027年3月1日 截止",
        "detail_url": "https://example/jobs/j1",
        "last_seen_at": "2026-12-01T10:00:00+08:00",
        "company_nature": "央企",
        "position_type": "校招",
    }
}


def test_citation_valid():
    result = validate(
        [{"job_id": "j1", "field": "degree_text", "value": "本科及以上", "claim": "要求本科"}],
        JOBS,
    )
    assert result["ok"]
    assert result["citations"][0]["field_label"] == "学历要求"


def test_citation_rejects_unknown_job():
    result = validate(
        [{"job_id": "nope", "field": "degree_text", "value": "本科及以上"}], JOBS
    )
    assert not result["ok"]
    assert result["dropped"][0]["reason"] == "job_not_found"


def test_citation_rejects_mismatched_value():
    result = validate(
        [{"job_id": "j1", "field": "degree_text", "value": "硕士及以上"}], JOBS
    )
    assert not result["ok"]
    assert result["dropped"][0]["reason"] == "value_mismatch"


def test_citation_rejects_unknown_field():
    result = validate([{"job_id": "j1", "field": "salary", "value": "20k"}], JOBS)
    assert not result["ok"]


def test_rewrite_blocks_new_number():
    result = check("负责知识库问答，命中率 88%。", "负责知识库问答，命中率 95%。")
    assert result["blocked"]
    assert result["violations"][0]["type"] == "new_number"


def test_rewrite_blocks_new_entity():
    result = check(
        "在腾讯科技有限公司实习三个月。",
        "在腾讯科技有限公司和阿里巴巴科技有限公司实习三个月。",
    )
    assert result["blocked"]
    assert any(v["type"] == "new_entity" for v in result["violations"])


def test_rewrite_allows_rephrase_with_same_facts():
    original = "负责 K12 英语知识库问答系统，命中率 88%。"
    rewritten = "负责 K12 英语知识库问答系统，问答命中率达到 88%。"
    result = check(original, rewritten)
    assert not result["blocked"]


def test_scoring_returns_components():
    profile = {
        "education": {
            "degree": "本科",
            "major": "数据科学与大数据技术",
            "graduation_year": 2027,
        },
        "preferences": {"cities": ["成都"], "natures": ["央企"]},
        "skills": ["Python", "SQL"],
    }
    result = score(JOBS["j1"], profile)
    assert result["total"] > 0
    assert len(result["components"]) == 6
    assert result["max"] == 100

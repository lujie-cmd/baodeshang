import json

from fastapi.testclient import TestClient

from app import db
from app.main import app

JOB = {
    "id": "11111111-1111-1111-1111-111111111111",
    "title": "财务管理岗",
    "company": "中国示例集团有限公司",
    "company_nature": "央企",
    "degree_text": "本科及以上",
    "degree_level": 4,
    "major_text": "会计学, 财务管理",
    "major_list": json.dumps(["会计学", "财务管理"], ensure_ascii=False),
    "grad_year": 2027,
    "position_type": "校招",
    "city": "成都市",
    "province": "四川",
    "location_text": "成都市",
    "deadline_at": "2027-03-01",
    "deadline_text": "2027年3月1日 截止",
    "published_at": "2026-12-01",
    "source_badge": "官网",
    "detail_url": "https://www.zhidianmijin.com.cn/jobs/11111111-1111-1111-1111-111111111111",
    "first_seen_at": "2026-12-01T10:00:00+08:00",
    "last_seen_at": "2026-12-01T10:00:00+08:00",
    "source_query": "校招/财务/latest_desc",
}


def seed():
    conn = db.connect()
    conn.execute(
        f"INSERT OR REPLACE INTO jobs ({','.join(JOB)}) VALUES ({','.join('?' for _ in JOB)})",
        tuple(JOB.values()),
    )
    conn.commit()
    conn.close()


def test_health_and_jobs():
    with TestClient(app) as client:
        seed()
        health = client.get("/api/health").json()
        assert health["ok"] and health["jobs_count"] >= 1

        listing = client.get("/api/jobs", params={"q": "财务"}).json()
        assert listing["total"] >= 1
        assert listing["items"][0]["title"] == "财务管理岗"

        detail = client.get(f"/api/jobs/{JOB['id']}").json()
        assert detail["job"]["id"] == JOB["id"]
        assert detail["eligibility"]["verdict"] in ("eligible", "needs_review", "ineligible")


def test_profile_and_eligibility():
    with TestClient(app) as client:
        seed()
        resp = client.patch(
            "/api/profile",
            json={
                "patch": {
                    "education": {
                        "degree": "本科",
                        "major": "会计学",
                        "graduation_year": 2027,
                        "status": "在读",
                    }
                }
            },
        )
        assert resp.status_code == 200
        profile = resp.json()["profile"]
        assert profile["education"]["major"] == "会计学"

        result = client.post("/api/eligibility", json={"job_id": JOB["id"]}).json()
        assert result["verdict"] == "eligible"
        assert result["source_url"].endswith(JOB["id"])


def test_chat_stream_falls_back_without_key():
    with TestClient(app) as client:
        seed()
        with client.stream("POST", "/api/chat", json={"message": "给我推荐财务岗位"}) as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())
        assert "event: meta" in body
        assert "event: delta" in body
        assert "event: done" in body
        assert "财务管理岗" in body


def test_chat_history_survives_navigation():
    with TestClient(app) as client:
        seed()
        client.post("/api/chat", json={"message": "给我推荐财务岗位"})
        history = client.get("/api/chat").json()
        assert len(history["items"]) >= 2
        roles = [item["role"] for item in history["items"]]
        assert "user" in roles and "assistant" in roles
        assistant = [i for i in history["items"] if i["role"] == "assistant"][-1]
        assert assistant["content"]
        assert assistant["jobs"]


def test_tracker_roundtrip():
    with TestClient(app) as client:
        seed()
        assert client.post("/api/tracker", json={"job_id": JOB["id"], "status": "saved"}).status_code == 200
        items = client.get("/api/tracker").json()["items"]
        assert any(i["job_id"] == JOB["id"] for i in items)
        assert client.delete(f"/api/tracker/{JOB['id']}").status_code == 200

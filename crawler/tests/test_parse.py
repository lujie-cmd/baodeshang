import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from parse import normalize_city, parse_card, province_of  # noqa: E402

META = {
    "fetched_at": "2026-12-01T16:00:00Z",
    "type": "校招",
    "query": "财务",
    "sort": "latest_desc",
}


def make_card(lines, reqs):
    return {
        "href": "/jobs/11111111-2222-3333-4444-555555555555?returnTo=%2Fjobs",
        "title": lines[0],
        "reqs": reqs,
        "lines": lines,
    }


def test_full_card():
    card = make_card(
        [
            "申能商服数智化管培生-财务方向（2027届）",
            "硕士及以上",
            "27届",
            "校招",
            "上海市·黄浦区",
            "2027年2月9日 截止",
            "申能集团商务服务有限公司",
            "地方国企",
            "官网",
            "2026年12月1日 发布",
        ],
        ["硕士及以上", "27届", "校招"],
    )
    job = parse_card(card, META)
    assert job["id"] == "11111111-2222-3333-4444-555555555555"
    assert job["degree_level"] == 5
    assert job["grad_year"] == 2027
    assert job["position_type"] == "校招"
    assert job["city"] == "上海市"
    assert job["province"] == "上海"
    assert job["deadline_at"] == "2027-02-09"
    assert job["company"] == "申能集团商务服务有限公司"
    assert job["company_nature"] == "地方国企"
    assert job["source_badge"] == "官网"
    assert job["published_at"] == "2026-12-01"


def test_urgent_status_and_address_location():
    card = make_card(
        [
            "社区经理",
            "大专",
            "江苏省、瑞金路街道、南京市秦淮区金蝶软件园D栋601室",
            "2026年12月11日 截止",
            "本月截止",
            "剩 9 天",
            "中国联合网络通信有限公司南京市秦淮区分公司",
            "央企",
            "官网",
            "2026年11月11日 发布",
        ],
        ["大专"],
    )
    job = parse_card(card, META)
    assert job["degree_level"] == 3
    assert job["city"] == "南京市"
    assert job["province"] == "江苏"
    assert job["company"] == "中国联合网络通信有限公司南京市秦淮区分公司"
    assert job["position_type"] == "校招"  # 回退到查询类型


def test_no_fixed_deadline_and_no_degree():
    card = make_card(
        [
            "执纪审查(2027届校园招聘)",
            "27届",
            "校招",
            "法学, 纪检监察, 审计, 财务会计类",
            "上海市",
            "无固定截止日期",
            "中核海洋核动力发展有限公司",
            "央企",
            "官网",
            "2026年12月1日 发布",
        ],
        ["27届", "校招", "法学, 纪检监察, 审计, 财务会计类"],
    )
    job = parse_card(card, META)
    assert job["degree_text"] is None
    assert job["deadline_at"] is None
    assert job["deadline_text"] == "无固定截止日期"
    assert job["major_list"] == ["法学", "纪检监察", "审计", "财务会计类"]
    assert job["grad_year"] == 2027


def test_city_normalization():
    assert normalize_city("天津市·河东区") == "天津市"
    assert normalize_city("广东省") is None
    assert normalize_city("黔东南苗族侗族自治州") == "黔东南苗族侗族自治州"
    assert province_of("石家庄市") == "河北"
    assert province_of("广东省") == "广东"

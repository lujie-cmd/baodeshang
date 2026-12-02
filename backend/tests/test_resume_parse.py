from app.services.resume_parse import extract_fields


def test_cet_without_score_not_mistaken_for_birth_year():
    text = "证书：CET-4\n出生日期：2002年02月\n政治面貌：团员"
    fields = extract_fields(text)
    assert fields["language"]["cet4"] is None
    assert fields["politics"] == "共青团员"


def test_cet_with_score():
    text = "英语：CET-6 530，CET-4 560"
    fields = extract_fields(text)
    assert fields["language"]["cet6"] == 530
    assert fields["language"]["cet4"] == 560


def test_grad_year_ignores_work_experience_dates():
    text = (
        "教育经历\n"
        "重庆邮电大学移通学院\n"
        "数据科学与大数据技术\n"
        "2020/09 - 2024/06\n"
        "工作经历\n"
        "重庆思静科技集团\n"
        "2024/06 - 2026/11\n"
    )
    fields = extract_fields(text)
    assert fields["education"]["graduation_year"] == 2024


def test_grad_year_from_same_line():
    text = "教育背景\n山西科技学院 电子信息工程 ｜ 本科 ｜ 2022.09 - 2026.06\n"
    fields = extract_fields(text)
    assert fields["education"]["graduation_year"] == 2026
    assert fields["education"]["degree"] == "本科"


def test_work_years_from_experience_block():
    text = (
        "教育经历\n"
        "重庆邮电大学 数据科学与大数据技术\n"
        "2020/09 - 2024/06\n"
        "工作经历\n"
        "重庆思静科技集团\n"
        "2024/06 - 2026/11\n"
        "项目经历\n"
        "某项目 2026/01 - 2026/02\n"
    )
    fields = extract_fields(text)
    assert fields["work_years"] == 2.4


def test_major_and_politics():
    text = "重庆邮电大学 数据科学与大数据技术\n政治面貌：中共党员"
    fields = extract_fields(text)
    assert fields["education"]["major"] == "数据科学与大数据技术"
    assert fields["politics"] == "中共党员"

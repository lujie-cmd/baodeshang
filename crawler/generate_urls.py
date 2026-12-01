"""生成采集 URL 矩阵。

职点迷津的列表页带查询参数时是客户端渲染，每页只开放 20 条（第 2 页起需登录），
所以用「央国企 × 招聘类型 × 关键词 × 排序」组合枚举首屏，再按 UUID 去重。
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path
from urllib.parse import urlencode

BASE = "https://www.zhidianmijin.com.cn/jobs"

KEYWORDS = [
    # 技术
    "算法", "软件", "开发", "数据", "人工智能", "计算机", "通信", "电气",
    "机械", "自动化", "化工", "能源", "电力", "材料", "土木", "建筑",
    "水利", "测绘", "环境", "安全", "车辆", "航空", "航天", "船舶",
    "冶金", "矿业", "地质", "食品", "生物", "医药", "检测", "质量",
    "工艺", "设备", "运维", "测试", "前端", "后端", "嵌入式", "芯片",
    # 职能
    "财务", "会计", "审计", "税务", "法务", "人力", "行政", "党建",
    "文秘", "档案", "新闻", "宣传", "市场", "销售", "采购", "供应链",
    "物流", "运营", "项目", "管培", "综合管理", "金融", "投资", "风控",
    "统计", "数学", "翻译", "教育", "国际贸易", "商务",
]

TYPES = ["校招", "实习"]
SORTS = [("latest", "desc"), ("deadline", "asc")]
# 第二轮：换排序字段，首屏 20 条与第一轮几乎不重叠
SORTS_EXTRA = [("company", "asc"), ("title", "asc"), ("degree", "asc")]

ROOT = Path(__file__).resolve().parent.parent


def build(sorts: list[tuple[str, str]]) -> list[dict]:
    items: list[dict] = []
    for position_type in TYPES:
        for keyword in KEYWORDS:
            for sort, direction in sorts:
                params = urlencode(
                    {
                        "companyNature": "央国企",
                        "positionType": position_type,
                        "query": keyword,
                        "sort": sort,
                        "direction": direction,
                        "page": 1,
                    }
                )
                items.append(
                    {
                        "url": f"{BASE}?{params}",
                        "query": keyword,
                        "type": position_type,
                        "sort": f"{sort}_{direction}",
                    }
                )
    random.Random(42).shuffle(items)
    return items


def main() -> None:
    extra = "--extra" in sys.argv
    urls = build(SORTS_EXTRA if extra else SORTS)
    name = "urls_extra.json" if extra else "urls.json"
    out = ROOT / "data" / name
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(urls, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(urls)} urls -> {out}")


if __name__ == "__main__":
    main()

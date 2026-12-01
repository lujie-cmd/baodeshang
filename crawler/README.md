# 岗位采集器（P1）

从职点迷津**公开列表页**采集岗位卡片，落地为结构化岗位库。不登录、不调用站内 API、不抓详情页。

## 为什么用浏览器

实测：`/jobs` 不带参数时服务端渲染 20 条卡片；**带任何查询参数（筛选/搜索）时改为客户端渲染**，SSR HTML 里没有卡片。因此采集必须让页面执行 JS——用 ego-browser 打开页面后从 DOM 抽取 `[data-job-card]`。

约束（2026-12-01 实测）：

- 每个查询只开放第 1 页 20 条，第 2 页起提示登录；
- 详情页、公司页、公告页均跳转 `/sign-in`，所以**拿不到 JD 正文与公告原文**；
- `robots.txt` 允许抓页面、禁止 `/api/`，本采集器只走页面。

## 流程

```bash
# 1. 生成 URL 矩阵（央国企 × 校招/实习 × 关键词 × 排序）
python crawler/generate_urls.py        # -> data/urls.json

# 2. 浏览器采集（可断点续跑，进度写 data/crawl_progress.json）
ego-browser nodejs < crawler/collect.mjs
#    本轮数量由 crawler/config.json 的 maxPerRun 控制

# 3. 解析与导出
python crawler/parse.py
#    -> data/jobs.jsonl、data/jobs.csv、data/crawl_manifest.json
```

## 采集矩阵

- 单位性质：央国企（含央企与地方国企）
- 招聘类型：校招、实习
- 关键词：70 个（技术 40 + 职能 30）
- 排序：最新发布（`latest_desc`）、最早截止（`deadline_asc`）
- 合计 280 次请求，间隔 2.5 秒 + 0-0.8 秒抖动

## 字段解析

卡片文本的稳定结构：

```
标题
[学历] [届别] [招聘类型] [专业]
地点
截止日期
[本月截止 / 剩 N 天]
单位名称
单位性质
来源标记（官网/第三方）
发布时间
```

解析规则（全部确定性、无模型）：

- 截止行的上一行 = 地点；跳过状态标签后第一行 = 单位；
- 学历 → `degree_level`（大专 3 / 本科 4 / 硕士 5 / 博士 6）；
- `27届`/`2027届` → `grad_year`；
- 地点归一化为城市，同时保留 `location_text` 与 `province`；
- 剩余要求项合并为 `major_text`，并拆分为 `major_list`。

## 已知限制

- 无 JD 正文、无公告原文、无报名入口 → 资格判定只能覆盖 学历/专业/届别/类型/截止，其余维度必须标"未知"。
- 部分岗位卡片本身不写学历/专业，属源数据缺失，不做猜测。
- `deadline_at` 为空可能是"无固定截止日期"或解析失败，二者用 `deadline_text` 区分。
- 数据是采集时点快照，不保证与官网实时一致。

## 测试

```bash
python -m pytest crawler/tests -q
```

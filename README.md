# 报得上（baodeshang）

央国企校招 AI 求职助手。用职点迷津公开岗位数据，回答"**这个岗位你到底能不能报**"，并且每句话都能点回依据。

- 线上地址：http://47.111.72.251:8080
- 演示账号：`demo@baodeshang.local`（密码见提交说明；免登录也能使用全部功能）
- 可信评测：`/eval` · 能力边界：`/about`

## 它解决什么

央国企校招的"能不能报"是规则问题：学历、专业目录、届别、招聘类型、截止时间，任何一项不满足，简历再好也报不上。市面上多数求职工具只做语义匹配，本项目把**资格硬筛**和**逐句引用**做成核心：

- 资格判定由**纯规则引擎**完成，模型不参与；
- 每条岗位事实带原链接与抓取时间；
- 卡片没有的维度（党员/四六级/年龄/院校/生源地）一律标"需核对原公告"；
- 简历改写只允许重排，新增数字/单位/学历会被拦截。

## 功能

| 模块 | 说明 |
| --- | --- |
| 对话 | 多轮、流式；推荐岗位、单岗核验、截止查询、岗位对比；自动从对话补全画像 |
| 岗位库 | 关键词/城市/学历/类型/截止筛选，分页 |
| 岗位详情 | 字段卡、资格判定表、匹配分项、原链接、收藏、加入对比 |
| 简历与画像 | PDF（含扫描件）/图片/Word/TXT/MD/HTML/RTF 上传，字段确认后入库，可一键删除 |
| 收藏与投递 | 状态台账（收藏/准备/已投/面试/结束），不代投 |
| 可信评测 | 90 条用例（70 确定性 + 20 模型拒答），当前 90/90，失败案例公开 |

## 文档

- [需求文档（PRD，含思维导图）](docs/需求文档.md)
- [项目文档合集（计划 + 可信 + 数据 + 工时）](docs/项目文档合集.md)
- [文档索引](docs/README.md)

## 技术栈

- 后端：Python 3.11 · FastAPI · SQLite(WAL) · httpx
- 前端：React 18 · Vite · TypeScript（手写 CSS）
- 模型：DeepSeek（OpenAI 兼容）；未配置 key 时自动降级为规则模式
- 简历解析：PyMuPDF · python-docx · BeautifulSoup · RapidOCR（可选）
- 部署：Docker Compose · Nginx · GitHub Actions（push 即部署）

## 本地运行

```bash
# 后端
python -m venv .venv && source .venv/Scripts/activate
pip install -i https://mirrors.aliyun.com/pypi/simple/ -r backend/requirements.txt
cd backend && uvicorn app.main:app --reload --port 8000

# 前端（另开终端）
cd frontend
npm install
npm run dev          # http://localhost:5173 ，/api 代理到 8000
```

数据：把 `data/jobs.jsonl` 放到仓库 `data/` 下，后端首次启动会自动导入 SQLite。

## 采集岗位数据

```bash
python crawler/generate_urls.py            # 生成 URL 矩阵
ego-browser nodejs < crawler/collect.mjs   # 浏览器采集（断点续跑）
python crawler/parse.py                    # 解析 -> data/jobs.jsonl / csv / manifest
```

详见 `crawler/README.md`。采集只走公开列表页，不登录、不调用站内 API、间隔 2.5 秒。

## 评测

```bash
cd backend
python tests/run_eval.py      # 生成 data/eval_results.json
pytest -q                     # 单元 + 接口测试
```

## 部署

- 服务器：阿里云 ECS，Ubuntu 26.04，Docker + Compose
- 首次：`git clone` 到 `/opt/baodeshang`，`cp deploy/.env.example deploy/.env` 填 `DEEPSEEK_API_KEY`，`docker compose up -d --build`
- 之后：push 到 `main` → GitHub Actions（pytest → 构建前端 → rsync → 重建 → 健康检查）
- Secrets：`SSH_HOST` / `SSH_USER` / `SSH_KEY`
- 验证：`curl http://<IP>:8080/api/health`

> 服务器位于阿里云，拉取 Docker Hub 与 GitHub 均不稳定：基础镜像已预加载，pip 走阿里云镜像，代码由 Actions 主动 rsync 推送。

## 仓库结构

```
backend/          FastAPI：规则引擎、搜索、简历解析、对话编排、评测
frontend/         React SPA
crawler/          采集器与解析器
data/             jobs.jsonl / csv / manifest（运行库与上传件不入库）
deploy/           Dockerfile / compose / nginx
docs/             需求文档（PRD）、项目文档合集、计划/可信/数据/工时
```

## 已知限制（如实披露）

1. **没有 JD 正文与公告原文**：职点迷津详情页需登录，本项目无账号；资格判定只覆盖卡片字段。
2. 数据是抓取时点快照（约 2,000 条），不保证实时；截止日期以原公告为准。
3. 只覆盖公开列表中的央国企校招/实习，不覆盖社招全量与其他平台。
4. 不自动投递、不代填报名表、不承诺录取或内推。
5. 匿名会话换设备会丢历史；演示账号仅一份。
6. 无备案域名，通过 `IP:端口` 访问。
7. OCR 为可选依赖，未安装时图片/扫描件会返回明确提示。

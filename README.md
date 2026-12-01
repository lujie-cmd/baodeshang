# 报得上（baodeshang）

央国企校招 AI 求职助手。用职点迷津公开岗位数据，回答"这个岗位你到底能不能报"，并且每句话都能点回依据。

> 当前阶段：**P0 部署链路骨架**（FastAPI 健康检查 + Nginx 静态页 + Docker Compose + GitHub Actions）。业务代码在后续阶段加入。

## 仓库结构

```
backend/          FastAPI 服务（app/main.py 为入口）
deploy/           docker-compose / Dockerfile / nginx / 占位页
docs/             项目计划与交付文档
crawler/          岗位采集器（P1 加入）
frontend/         React SPA（P5 加入）
data/             运行时数据：jobs、SQLite、uploads（不入库）
```

## 本地运行

```bash
python -m venv .venv && source .venv/Scripts/activate   # Windows Git Bash
pip install -r backend/requirements.txt
cd backend && uvicorn app.main:app --reload --port 8000
# 验证
curl http://127.0.0.1:8000/api/health
```

前端占位页在 `deploy/www/index.html`，正式前端在 P5 替换为 `frontend/dist`。

## 部署（阿里云轻量 2C2G）

- 系统 Ubuntu 22.04，安全组开放 **22 / 8080**
- 首次：
  ```bash
  sudo mkdir -p /opt/baodeshang && sudo chown $USER /opt/baodeshang
  git clone <repo> /opt/baodeshang
  cd /opt/baodeshang/deploy
  cp .env.example .env   # 填 DEEPSEEK_API_KEY
  docker compose up -d --build
  ```
- 之后：`git push` 到 `main` → GitHub Actions 自动部署
- GitHub Secrets：`SSH_HOST`、`SSH_USER`、`SSH_KEY`
- 验证：`curl http://<IP>:8080/api/health` 返回 `{"ok":true,...}`

## 约定

- `main` 是唯一部署分支；功能在 `feat/*` 工作树开发，合并后部署。
- 密钥只放服务器 `deploy/.env` 与 GitHub Secrets，**不入库**。
- 线上版本以 `/api/health` 的 `commit` 与页脚 SHA 为准。

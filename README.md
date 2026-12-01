# 阅澜 Yuelane

**Read beyond the words.** 在文字之间，读见更广阔的世界。

阅澜是一款以阅读为中心的外刊学习工具。本仓库目前处于 Phase 0：包含前端品牌壳、后端健康检查、基础配置和数据库迁移入口。阅读器、词典、复习、AI 及用户系统均处于规划阶段。

## 目录

```text
Yuelane/
├── frontend/              React + TypeScript + Vite 前端
│   └── src/
│       ├── app/           应用入口和品牌壳
│       ├── components/    共用组件（预留）
│       ├── features/      发现、阅读、词汇、复习、报告、设置（预留）
│       ├── lib/           共用工具（预留）
│       └── styles/        全局样式
├── backend/               FastAPI、配置、数据库和迁移入口
│   ├── app/               API 与模块边界
│   ├── alembic/           Alembic 环境；尚无业务表
│   └── tests/             基础测试
├── data/                  本地 SQLite 数据目录，数据库文件不提交
├── design-system/         原始设计令牌、品牌资产和静态原型
├── docs/                  产品、架构与设计文档
├── scripts/               开发协作脚本与测试
├── .github/workflows/     GitHub Actions 工作流
├── .env.example           可选环境变量示例
└── compose.yaml           本地容器开发配置
```

## Windows PowerShell 本地启动

需要 Python 3.10+ 和 Node.js 20.19.x 或 22.12.0 及以上版本（建议使用受支持的 Node.js LTS）。在仓库根目录打开两个终端。

终端 1，后端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pip install -e ".[dev]"
Set-Location ..
python -m uvicorn app.main:app --app-dir backend --reload
```

终端 2，前端：

```powershell
Set-Location frontend
npm ci
npm run dev
```

前端默认地址为 `http://localhost:5173`；后端健康检查为 `http://127.0.0.1:8000/api/v1/health`，返回 `{"status":"ok"}`。前端开发服务器将 `/api` 请求代理到本地后端。

默认数据库路径为仓库根目录下的 `data/yuelane.db`。如需覆盖，可复制 `.env.example` 为 `.env` 并设置 `YUELANE_DATABASE_URL`，或设置同名环境变量。数据库父目录需事先存在。当前健康检查不连接数据库，也不会创建数据库文件或业务表。

迁移入口可在仓库根目录执行：

```powershell
python -m alembic -c backend/alembic.ini upgrade head
```

当前没有业务迁移；待确认模型后再添加。

## Docker Compose

安装并启动 Docker Desktop 后，在仓库根目录执行：

```powershell
docker compose up --build
```

前端为 `http://localhost:5173`，后端为 `http://localhost:8000/api/v1/health`。本地 `data/` 挂载到容器内 `/app/data`；通过 `Ctrl+C` 停止服务。Docker 构建需要下载基础镜像及项目依赖。

## 检查

```powershell
# 激活根目录 .venv 后，在仓库根目录运行
python -m pytest backend/tests
npm --prefix frontend run build
docker compose config
```

`design-system/index.html` 和 `design-system/layouts.html` 是设计展示与布局原型，不是业务实现。开始新功能前，请先阅读 `docs/` 与根目录 `AGENTS.md`。

## AI 辅助代码审查

代码推送和 PR 更新会触发构建及测试。PR 首次提交和后续更新会触发 AI 审查：首次审查 PR 变更，后续审查上次完整审查以来的新增提交。配置、数据范围和使用方法见 [AI 辅助代码审查](docs/AI_COLLABORATION.md)。

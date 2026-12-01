# 阅澜 Yuelane

**Read beyond the words.** 在文字之间，读见更广阔的世界。

阅澜是一款以阅读为中心的外刊学习工具。发现页提供续读入口、外刊分类浏览与个人文章区。粘贴英文纯文本即可导入并分组，外刊和导入文章都支持收藏。

阅读器支持按段落跳转、保存阅读位置、纸色和白色主题，以及字体、字号、行距和版心设置。朗读使用设备上可用的本地英语语音。生词本、复习和学习报告仍在规划中。

## 目录

```text
Yuelane/
├── frontend/              React + TypeScript + Vite 前端
│   ├── mocks/             本地开发和测试的内存 Mock
│   └── src/
│       ├── app/           应用入口、页面切换与导航
│       ├── components/    跨功能复用的控件与列表动效
│       ├── features/      文章库、阅读器和学习预览
│       ├── lib/           文章 API 与共用类型
│       └── styles/        全局与功能样式
├── backend/               FastAPI、配置、数据库和迁移入口
│   ├── app/               API、文章模型、查询和导入逻辑
│   ├── alembic/           数据库迁移
│   └── tests/             配置、健康检查与文章 API 测试
├── data/                  本地 SQLite 数据目录，数据库文件不提交
├── design-system/         原始设计令牌、品牌资产和静态原型
├── docs/                  产品、架构与设计文档
├── scripts/               开发协作脚本与测试
├── .github/workflows/     GitHub Actions 工作流
├── .env.example           可选环境变量示例
└── compose.yaml           本地容器开发配置
```

## 前端开发预览

在仓库根目录运行：

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

默认在 `http://localhost:5173` 启动。开发和测试模式自动注入 `frontend/mocks/` 的示例文章、词汇、复习卡和学习记录，无需启动后端。预览中的导入、收藏、生词编辑和复习评价保存在当前页面的内存中，重新加载页面时重置。正式构建不包含 Mock 和样例素材，生词本、复习和报告在真实学习数据接入前显示空态。

## Windows PowerShell 前后端联调

需要 Python 3.10+ 和 Node.js 20.19.x 或 22.12.0 及以上版本（建议使用受支持的 Node.js LTS）。在仓库根目录打开两个终端。

终端 1，后端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pip install -e ".[dev]"
Set-Location ..
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

终端 2，前端：

```powershell
Set-Location frontend
npm ci
npm run dev:api
```

前端默认地址为 `http://localhost:5173`。`dev:api` 将 `/api` 请求代理到本地后端。健康检查为 `http://127.0.0.1:8000/api/v1/health`，返回 `{"status":"ok"}`。

默认数据库是仓库根目录下的 `data/yuelane-local.db`。首次启动和更新数据版本后需运行迁移。新数据库的文章库为空。导入的文章、收藏与阅读位置写入 SQLite，阅读偏好保存在当前浏览器。

如需使用其他数据库路径，可复制 `.env.example` 为 `.env`，设置 `YUELANE_DATABASE_URL` 并确保父目录存在。若目录保留早期原型的 `data/yuelane.db`，应为本地版使用独立的数据库路径。`v2` 迁移清理由早期 `v1` 安装的示例文章及其阅读记录，保留用户通过导入功能创建的文章。

### 配置外刊来源

在 `.env` 中将 `YUELANE_ARTICLE_FEEDS` 配置为 JSON 列表。每项包含 `url` 和 `source`，可按来源设置 `topic` 与 `difficulty`。字段示例见 `.env.example`。重启后在发现页点击「更新外刊」。当前支持常见 RSS 和 Atom 订阅源中的全文条目，原文链接用于去重。正式环境默认没有预置来源，已有的本地导入文章可继续使用。

## Docker Compose

安装并启动 Docker Desktop 后，在仓库根目录执行：

```powershell
docker compose up --build
```

首次启动及更新后，在另一个终端运行 `docker compose exec backend python -m alembic -c backend/alembic.ini upgrade head`，完成后刷新页面。

前端为 `http://localhost:5173`，后端为 `http://localhost:8000/api/v1/health`。本地 `data/` 挂载到容器内 `/app/data`；通过 `Ctrl+C` 停止服务。Docker 构建需要下载基础镜像及项目依赖。

## 检查

```powershell
# 激活根目录 .venv 后，在仓库根目录运行
python -m pytest backend/tests
python -m alembic -c backend/alembic.ini check
npm --prefix frontend run build
docker compose config
```

`design-system/index.html` 和 `design-system/layouts.html` 是设计展示与布局原型，不是业务实现。开始新功能前，请先阅读 `docs/` 与根目录 `AGENTS.md`。

前端通过相同来源的 `/api/v1` 访问后端。Lucide 提供设计规范指定的导航和阅读工具图标。

## AI 辅助代码审查

代码推送和 PR 更新会触发构建及测试。PR 首次提交和后续更新会触发 AI 审查：首次审查 PR 变更，后续审查上次完整审查以来的新增提交。配置、数据范围和使用方法见 [AI 辅助代码审查](docs/AI_COLLABORATION.md)。

# 阅澜 Yuelane

**Read beyond the words.** 在文字之间，读见更广阔的世界。

阅澜是一款以阅读为中心的外刊学习工具。发现页优先接续最近未读完的文章，再根据正文难度、阅读目标和学习记录推荐下一篇。粘贴英文纯文本或输入公开网页链接即可导入并分组，外刊和导入文章都支持收藏。

阅读器支持按段落跳转、保存阅读位置、纸色和白色主题，以及字体、字号、行距和版心设置。朗读使用设备上可用的本地英语语音。阅读时点一下正文里的词即可查看义项；本地词典没有收录的词，可以自己写一句释义后收进生词本。收下的词按 FSRS 排期复习，学习报告汇总阅读时长、收词与复习保持情况。

网页链接由服务端抓取，并使用 Trafilatura 从公开 HTML 中提取标题、作者和正文。导入只接受公网 HTTP/HTTPS 地址，拒绝本机与内网目标，并在每次实际连接与重定向时重新校验解析地址；整个抓取过程共享 10 秒截止时间，网页上限 2 MB，正文上限 12 万字符。规范化后的最终地址在当前用户可见范围内去重，云模式不同账户可以各自导入同一来源。

**本地版支持多个档案。** 生词本、阅读进度、复习和画像按档案保存，文章库共用。全新安装可通过引导做一份可跳过的调查、挑选订阅源并创建第一个档案。调查用于匹配下一篇文章和初始化部分词义的辅助等级。「用户」页可切换、创建或删除本地档案，并在「阅读档案」里整理最近阅读与自己的文章。托管账户模式的登录、资料隔离和管理入口见 [部署说明](docs/DEPLOYMENT.md)。

正文提示跟随当前语境里的具体义项逐步减弱。词典释义和本地句子结构由读者主动打开。潮汐图汇总段落停留、查词与解析请求。「阅读练习」提供无辅助阅读、陌生语境作答和第 1、7、30 天复测。服务端评分并返回原句证据，报告按分项展示题数和正确率。

阅读、训练和报告中提供以下辅助能力：

- **SyntaxLab**：主干提取、显式从句折叠、结构关系与语法成分解释。
- **简化阅读**：在阅读器中生成简化英文与中文解释，附逐句对应与数字核对。
- **Perspective**：同一事件多篇报道的共同事实、不同重点与措辞线索，并关联原文证据。
- **Independence Index**：透明的个人阅读独立性评分与本地历史趋势。

## 目录

```text
Yuelane/
├── frontend/              React + TypeScript + Vite 前端
│   └── src/
│       ├── app/           应用入口、页面切换与导航
│       ├── components/    跨功能复用的控件与列表动效
│       ├── features/      发现、阅读、训练与学习跟踪
│       ├── lib/           文章 API 与共用类型
│       └── styles/        全局与功能样式
├── backend/               FastAPI、配置、数据库和迁移入口
│   ├── app/               API、文章库、学习算法与模型
│   ├── alembic/           数据库迁移
│   └── tests/             配置、文章与学习功能测试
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

默认在 `http://localhost:5173` 启动。前端不再内置示例数据，所有页面都读取 `/api/v1`，因此需要先启动后端（见下一节）。文章库为空时，发现页会提示用「导入文章」粘贴英文原文，或在 `.env` 配置外刊订阅源。新的数据库不含任何预置文章。

## Windows PowerShell 前后端联调

需要 Python 3.10+ 和 Node.js 20.19.x 或 22.12.0 及以上版本（建议使用受支持的 Node.js LTS）。在仓库根目录打开两个终端。

终端 1，后端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
Set-Location backend
python -m pip install -e ".[dev]"
python -m pip install -r requirements-nlp.txt
Set-Location ..
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

终端 2，前端：

```powershell
Set-Location frontend
npm ci
npm run dev
```

前端默认地址为 `http://localhost:5173`，`/api` 请求一律代理到本地后端。`dev` 与 `dev:api` 现在完全等价，后者保留为兼容别名。健康检查为 `http://127.0.0.1:8000/api/v1/health`，返回 `{"status":"ok"}`。

默认数据库是仓库根目录下的 `data/yuelane-local.db`。首次启动和更新数据版本后需运行迁移。新数据库的文章库为空。导入的文章、收藏与阅读位置写入 SQLite，阅读偏好保存在当前浏览器。

如需使用其他数据库路径，可复制 `.env.example` 为 `.env`，设置 `YUELANE_DATABASE_URL` 并确保父目录存在。若目录保留早期原型的 `data/yuelane.db`，应为本地版使用独立的数据库路径。`v2` 迁移清理由早期 `v1` 安装的示例文章及其阅读记录，保留用户通过导入功能创建的文章。

`v4` 迁移创建分析缓存与独立阅读评估表；紧随其后的两个迁移建立 LexiDNA、TideFade、TideMap 与 ContextEcho 所需的词义、掌握度和语境索引表。`v15` 把文章 URL 唯一性拆分为公共文章与账户私有文章两个作用域。Local Edition 默认在启动时补齐当前模型表；可通过 `YUELANE_AUTO_CREATE_SCHEMA=false` 关闭自动建表，仅使用 Alembic。

### 配置外刊来源

默认预置五个提供**全文条目**的英文来源，无需配置即可在发现页点击「更新外刊」：

| 来源 | 主题 | 难度 |
| --- | --- | --- |
| ProPublica | 社会 | 进阶 |
| The Markup | 技术 | 进阶 |
| MIT News | 科学 | 中级 |
| KFF Health News | 社会 | 中级 |
| Open Culture | 文化 | 入门 |

选源标准是「订阅源本身带全文」：绝大多数媒体只提供摘要，而外刊更新不会追抓摘要指向的原文网页，摘要条目会被直接跳过。用户仍可在「导入文章」中显式提交公开网页链接。加 `User-Agent` 之前，部分出版方还会把默认的 Python 客户端当作爬虫拒绝。

更新外刊时，条目自带的封面图（`media:content`、`thumbnail`、`enclosure` 或正文首张图片）会随文章一并保存；已有文章缺少封面时，下一次更新会补上。

要换成自己的来源，在 `.env` 中把 `YUELANE_ARTICLE_FEEDS` 设为 JSON 列表（每项含 `url` 与 `source`，可选 `topic`、`difficulty`），最多五项；设为 `[]` 可关闭预置。修改后重启，再到发现页点击「更新外刊」。原文链接用于去重，重复点击不会重复导入。

## 功能 API

所有接口位于 `/api/v1`：

| 方法 | 路径 | 用途 |
| --- | --- | --- |
| `GET` | `/health` | 进程健康检查 |
| `GET/POST` | `/articles` | 文章列表与导入 |
| `POST` | `/integrations/articles/import-link` | 从公开网页链接导入文章 |
| `GET/PUT` | `/articles/{article_id}` | 文章详情、进度和收藏 |
| `POST` | `/labs/syntax/analyze` | 分析一个英文句子 |
| `POST` | `/labs/mirror/read` | 生成简化文章与句段对应 |
| `POST` | `/labs/perspective/compare` | 比较同一事件的多篇报道 |
| `POST` | `/labs/independence/assess` | 计算并保存个人独立性评估 |
| `GET` | `/labs/independence/history` | 读取本地个人评估历史 |
| `GET` | `/labs/capabilities` | 读取功能与 AI 配置能力 |
| `POST` | `/lexicon/resolve` | 判定词形在句中的义项 |
| `POST` | `/lexicon/annotate` | 批量标注句子中的词义 |
| `POST` | `/lexicon/occurrences` | 记录义项出现位置 |
| `GET` | `/mastery/{word_sense_id}` | 读取义项掌握度与辅助等级 |
| `POST` | `/mastery/events` | 提交掌握度事件 |
| `GET` | `/articles/{article_id}/sense-marks` | 取回文章的义项标记 |
| `POST` | `/articles/{article_id}/paragraph-events` | 上报段落级阅读事件 |
| `GET` | `/articles/{article_id}/tide-map` | 读取阅读潮汐图 |
| `GET` | `/articles/{id}/marks` | 段落级词义标记与辅助等级 |
| `POST` | `/articles/{uid}/paragraph-events` | 上报段落行为 |
| `GET` | `/articles/{uid}/tide-map` | 阅读潮汐图 |
| `POST` | `/echo/sentences` | 建立语境索引 |
| `GET` | `/echo/candidates` | 查找未读语境中的重逢句子 |
| `POST` | `/echo/attempts` | 记录语境重逢作答 |
| `GET/POST` | `/vocabulary` | 生词本列表与收词 |
| `DELETE` | `/vocabulary/{word_sense_id}` | 移出生词本 |
| `GET` | `/review/queue` | 到期复习卡片与间隔预览 |
| `POST` | `/review/{card_id}/grade` | 提交复习评分 |
| `GET` | `/review/forecast` | 未来到期分布 |
| `POST` | `/insights/reading-time` | 上报阅读时长 |
| `GET` | `/insights/report` | 学习报告统计 |
| `POST` | `/insights/ai-summary` | 基于近 30 天学习记录生成 AI 解读 |

接口字段、响应结构和示例见 [功能 API](docs/API.md)，评分与证据口径见 [学习与差异化功能算法](docs/ALGORITHM.md)，差异化模块与阅读模块的对接约定见 [差异化模块对接说明](docs/INTEGRATION.md)。

文章详情额外返回 `uid`：`/articles/{article_id}/sense-marks`、`/articles/{article_id}/paragraph-events`、`/articles/{article_id}/tide-map` 里的 `article_id` 就是这个 UUID，其余文章接口使用整数 id。文章入库时建立语境索引，首次打开时完成一次词义标注。

## 可选 AI 配置

报道比较、阅读器语境解释及 MirrorRead 的 AI 改写需要 OpenAI 兼容的 `/chat/completions` 接口。将 `.env.example` 复制为 `.env` 后设置：

```dotenv
YUELANE_AI_BASE_URL=https://api.example.com/v1
YUELANE_AI_API_KEY=replace-with-server-side-key
YUELANE_AI_MODEL=model-name
```

密钥只由后端读取。简化阅读会校验 AI 输出是否覆盖全部原句并保留全部数字；校验失败时提示重试。

也可以使用本机运行的 OpenAI 兼容服务。Windows NVIDIA GPU 用户可从 [llama.cpp 官方发行页](https://github.com/ggml-org/llama.cpp/releases)下载匹配的 CUDA 13 程序和运行库，将它们分别解压到 `data/local-ai/runtime` 和 `data/local-ai/cuda`；将 [Qwen3.5-4B Q4_K_M](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF) 模型文件放到 `data/local-ai/`。在 `.env` 中设置 `YUELANE_AI_BASE_URL=http://127.0.0.1:18080/v1`、独立随机的 `YUELANE_AI_API_KEY`、`YUELANE_AI_MODEL=qwen3.5-4b` 及 `YUELANE_AI_TIMEOUT_SECONDS=120`，然后执行 `./scripts/start-local-ai.ps1`。脚本仅绑定回环地址并使用配置的密钥。模型和运行程序存放在本地数据目录，不纳入 Git。

LexiDNA 的词义判定不依赖在线模型，词典按三层取用：

1. **手写种子义项**——8 个常用词根、17 条义项，带人工撰写的辨义线索，判定质量最高，优先回答；
2. **内置词典**——随仓库分发的两万高频词（约 3.4 万义项，源自 MIT 许可的 ECDICT，见 `backend/app/resources/ECDICT-LICENSE.txt`），克隆即用，无需联网；
3. **完整 ECDICT**（可选）——把 `data/ecdict.db` 放好后由 `YUELANE_ECDICT_PATH` 指向它，覆盖约 77 万词条。

内置词典覆盖不到的专有名词与低频词，可以在阅读器里自己写释义后收进生词本。

## 本地数据库备份与恢复

本地版可在「用户 → 档案」下载数据库快照。也可停止前后端服务，在仓库根目录激活 `.venv` 后运行：

```powershell
python -m app.local_backup export data/backup.db
python -m app.local_backup restore data/backup.db --safety-copy data/before-restore.db --confirm
```

备份包含整个本地数据库的所有档案、共享文章和设置，可能包含 AI 密钥，请妥善保存。命令不会覆盖已有备份文件；恢复前会创建独立的恢复前副本，只接受数据库完整且迁移版本相同的备份。此命令仅支持本地 SQLite，不适用于托管账户模式或 PostgreSQL。恢复覆盖整个本地数据库，不是单个档案的合并导入。

托管账户可以在用户页导出个人数据 JSON，包含个人档案、导入文章及学习记录，不含登录凭据或 AI 设置。该文件用于查阅，不支持导入恢复；托管数据库的备份和恢复由部署方负责。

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

界面设计与组件约定见 [阅澜设计语言](docs/design-language.md)。当前运行值以 `design-system/tokens.css` 为准。开始新功能前，请先阅读 [项目文档索引](docs/README.md)与根目录 `AGENTS.md`。

前端通过相同来源的 `/api/v1` 访问后端。Lucide 提供设计规范指定的导航和阅读工具图标。

真实构建、API 测试和响应式走查结果应以实际执行记录为准；仅完成代码检查不等于通过视觉或无障碍验收。

## AI 辅助代码审查

代码推送和 PR 更新会触发构建及测试。AI 审查只在 PR 的首次 CI 时执行一次，审查完整的 PR 变更；之后向同一 PR 追加的提交不再触发审查，需要重审时手动运行工作流。配置、数据范围和使用方法见 [AI 辅助代码审查](docs/AI_COLLABORATION.md)。

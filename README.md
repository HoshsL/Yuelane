# 阅澜 Yuelane

**Read beyond the words.** 在真实英文阅读中积累词汇、复习，并逐步提高独立阅读能力。

阅澜是一款本地优先的英文阅读学习应用。导入文章或从订阅源发现内容，在阅读中查词、收藏句子；训练与报告连接阅读记录、词汇复习和可核对的原文证据。AI 能力接入兼容 OpenAI 的服务，支持本地部署。

## 功能

- **阅读**：文章发现、网页或文本导入、分组收藏、续读、朗读、点词与划词翻译。
- **学习**：生词本、收藏句、FSRS 复习、句子结构训练和独立阅读练习。
- **AI 辅助**：语境解释、翻译、按段对照的简化阅读，以及基于近期记录的学习解读。
- **数据与部署**：本机多档案，或启用托管账户与服务端资料隔离。

AI 输出需要结合原文判断。服务未配置或不可用时，相关 AI 功能会提示错误。

## 快速开始

需要 Python 3.10+ 和 Node.js 20.19+ 或 22.12+。以下命令在仓库根目录的 Windows PowerShell 中执行，分别启动两个终端。

后端：

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e './backend[dev]'
python -m pip install -r backend/requirements-nlp.txt
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

前端：

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

打开 <http://localhost:5173>。后端健康检查为 <http://127.0.0.1:8000/api/v1/health>，交互式 API 文档为 <http://127.0.0.1:8000/docs>。首次运行创建本地档案；默认 SQLite 数据库位于 `data/yuelane-local.db`。导入文章或使用发现页更新外刊开始阅读。

也可以运行 `docker compose up --build` 启动本地开发环境。其他部署和托管账户配置见[部署说明](docs/DEPLOYMENT.md)。

## 配置 AI

可在应用的「用户 → AI 接口」配置本地档案的 OpenAI 兼容服务；也可复制 `.env.example` 为 `.env`，由服务端设置：

```dotenv
YUELANE_AI_BASE_URL=http://127.0.0.1:18080/v1
YUELANE_AI_API_KEY=your-local-key
YUELANE_AI_MODEL=qwen3.5-4b
YUELANE_AI_TIMEOUT_SECONDS=120
```

本地 NVIDIA GPU 可使用 [llama.cpp CUDA 发行版](https://github.com/ggml-org/llama.cpp/releases)和 [Qwen3.5-4B GGUF](https://huggingface.co/ggml-org/Qwen3.5-4B-GGUF)：将程序解压至 `data/local-ai/runtime`，CUDA 运行库解压至 `data/local-ai/cuda`，Q4_K_M 模型保存为 `data/local-ai/Qwen3.5-4B-Q4_K_M.gguf`，然后运行 `./scripts/start-local-ai.ps1`。脚本使用 `.env` 中的模型名和密钥，只监听本机回环地址。模型文件和密钥不纳入版本控制。

完整环境变量见 [.env.example](.env.example)。外部 AI 服务会接收请求所需的文本和学习数据；按服务商的数据政策选择服务。

## 开发与验证

```powershell
npm --prefix frontend run build
python -m pytest backend/tests
python -m unittest discover -s scripts/tests -v
```

CI 执行前端类型检查与构建、后端测试及脚本测试。PostgreSQL 专项测试需要单独的测试数据库，见[部署说明](docs/DEPLOYMENT.md)。

```text
frontend/       React 应用与功能模块
backend/        FastAPI、算法、数据模型、迁移与测试
design-system/  品牌、视觉演示与运行令牌
docs/           产品、架构、API 与部署文档
scripts/        本地工具与 CI 脚本
```

进一步阅读：[架构](docs/ARCHITECTURE.md)、[API](docs/API.md)、[算法](docs/ALGORITHM.md)、[部署](docs/DEPLOYMENT.md)、[设计语言](docs/design-language.md)、[AI 代码审查](docs/AI_COLLABORATION.md)及[后续验证](docs/ROADMAP.md)。改动前请阅读 [AGENTS.md](AGENTS.md)，提交前运行上述检查并更新相关文档。

## 许可

项目采用 [MIT 许可证](LICENSE)。随附的 ECDICT 子集使用独立的 [MIT 许可](backend/app/resources/ECDICT-LICENSE.txt)；文章及第三方资产的使用需遵守各自的授权条款。

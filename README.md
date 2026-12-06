<div align="center">
  <img src="design-system/logo.svg" alt="阅澜 Yuelane" width="120" />

  # 阅澜 Yuelane

  **Read beyond the words.**

  在真实英文阅读中积累词汇，连接阅读、练习与复习，逐步提升独立阅读能力。

  [功能介绍](#功能介绍) · [快速开始](#快速开始) · [使用方式](#使用方式) · [技术栈](#技术栈) · [资源与许可](#第三方资源与许可证) · [AI 使用声明](#ai-工具使用声明)

  ![License: MIT](https://img.shields.io/badge/License-MIT-365e58?style=flat-square)
  ![Python](https://img.shields.io/badge/Python-3.10%2B-365e58?style=flat-square)
  ![Node.js](https://img.shields.io/badge/Node.js-20.19%2B%20%7C%2022.12%2B-365e58?style=flat-square)
</div>

---

## 项目简介

阅澜是一款本地优先的英文阅读学习应用。你可以导入文章或从订阅源发现内容，在阅读时查词、收藏句子，再通过练习、复习和学习报告回看自己的进展。应用将学习记录与原文证据连接起来，帮助阅读和复习形成闭环。

[观看产品演示](https://github.com/user-attachments/assets/180ab23d-336c-40ff-b63e-d951523df17c)

## 功能介绍

| 场景 | 你可以做什么 |
| --- | --- |
| **发现与阅读** | 从订阅源发现文章，导入网页或文本，分组收藏、续读、朗读，以及点词或划词翻译。 |
| **积累与复习** | 保存生词和句子，使用 FSRS 复习，并通过句子结构训练和独立阅读练习巩固理解。 |
| **AI 辅助** | 获取语境解释、翻译、按段对照的简化阅读，以及基于近期记录的学习解读。 |
| **本机档案** | 创建多个本地档案，分别保存阅读和学习记录。 |

AI 输出应结合原文判断；服务未配置或不可用时，相关功能会提示错误。

## 快速开始

### 运行环境

- Python **3.10+**。
- Node.js **20.19+（20.x）或 22.12+**，以及 npm。
- 以下示例使用 Windows PowerShell，并在仓库根目录执行；也可使用 Docker Compose 启动本地开发环境。

### 1. 启动后端

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e './backend[dev]'
python -m pip install -r backend/requirements-nlp.txt
python -m alembic -c backend/alembic.ini upgrade head
python -m uvicorn app.main:app --app-dir backend --reload
```

### 2. 启动前端

另开一个终端，在仓库根目录执行：

```powershell
npm --prefix frontend ci
npm --prefix frontend run dev
```

访问 **<http://localhost:5173>**。后端健康检查地址为 <http://127.0.0.1:8000/api/v1/health>，交互式 API 文档为 <http://127.0.0.1:8000/docs>。默认 SQLite 数据库位于 `data/yuelane-local.db`。

使用 Docker Compose 时，在仓库根目录运行：

```bash
docker compose up --build
```

## 使用方式

1. 首次打开应用时创建本地档案。
2. 导入文章或在发现页更新订阅源，选择文章开始阅读。
3. 阅读时查词、收藏句子；随后在学习和训练页面复习生词、练习句子结构并查看阅读记录。
4. 如需使用 AI 功能，在「用户 → AI 接口」配置 OpenAI 兼容服务。

## 技术栈

| 层次 | 技术 |
| --- | --- |
| 前端 | React、TypeScript、Vite、Tailwind CSS、Lucide React |
| 后端 | Python、FastAPI、SQLAlchemy、Alembic、Pydantic Settings |
| 数据与语言处理 | SQLite、spaCy、Trafilatura、ECDICT 子集 |
| 开发与部署 | npm、pytest、Docker Compose；可选 OpenAI 兼容 AI 服务 |

## 项目结构

```text
frontend/       React 应用与功能模块
backend/        FastAPI、算法、数据模型、迁移与测试
design-system/  品牌、视觉演示与运行令牌
docs/           架构、API 与设计文档
scripts/        本地工具与 CI 脚本
```

进一步阅读：[架构](docs/ARCHITECTURE.md) · [API](docs/API.md) · [算法](docs/ALGORITHM.md) · [设计语言](docs/design-language.md) · [AI 代码审查](docs/AI_COLLABORATION.md) · [后续验证](docs/ROADMAP.md)

## 开发与验证

改动前请阅读 [AGENTS.md](AGENTS.md)。以下命令分别检查前端构建、后端测试和脚本测试：

```powershell
npm --prefix frontend run build
python -m pytest backend/tests
python -m unittest discover -s scripts/tests -v
```

CI 执行前端类型检查与构建、后端测试及脚本测试。

## 第三方资源与许可证

- **项目代码**：采用 [MIT 许可证](LICENSE)。
- **ECDICT 词典**：随附词典是 [ECDICT](https://github.com/skywind3000/ECDICT) 的频率排序子集，采用 MIT 许可；版权及完整许可见 [ECDICT-LICENSE.txt](backend/app/resources/ECDICT-LICENSE.txt)。
- **依赖与语言模型**：前后端依赖分别列于 [frontend/package.json](frontend/package.json) 和 [backend/pyproject.toml](backend/pyproject.toml)；英文语言模型来源见 [requirements-nlp.txt](backend/requirements-nlp.txt)。各依赖和模型遵循其各自的上游许可证。
- **文章与订阅源**：文章版权归原权利人所有；导入、阅读或再分发内容时，请遵守相应来源的授权和使用条款。

## AI 工具使用声明

项目开发中使用 **Codex**，配合 **GPT-6.2 Sol** 和 **DeepSeek V4.1 Flash** 模型，辅助资料梳理、方案讨论以及代码与文档编写。

项目参与者负责项目功能与特点设计、外观选择，做出核心设计决策并完成实质性修改，同时对 AI 生成的内容进行审核、验证和微调，确认最终成果。AI 负责提供建议和辅助实现，不能替代参与者的判断与验证。

项目配置了使用 **DeepSeek V4.1 Flash** 的 **AI Review** 工作流，在满足服务配置和触发条件时辅助审查 Pull Request 变更；审查结果需要人工判断，不会自动批准或修改代码。配置方式与限制见 [AI 代码审查](docs/AI_COLLABORATION.md)。该工作流与产品中的 AI 功能相互独立。

## 团队分工

以下分工根据提交记录整理，成员称呼及具体职责可由团队确认和调整。

| 队员 | 分工 |
| --- | --- |
| 队长（HoshsL） | 项目整体规划、设计系统与界面体验，阅读、复习和学习报告等核心流程，以及 CI 和 AI Review 配置。 |
| 队员 1（Beluga-jxl） | 学习特色功能与算法相关开发，包括 TideFade、TideMap、LexiDNA、ContextEcho，以及阅读朗读和自定义来源预览。 |
| 队员 2（565kk） | 文章链接导入与句子结构分析，完善网页内容导入和 spaCy 依存句法分析。 |

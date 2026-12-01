# 技术架构

## 总体方案
Web 前后端分离 + Monorepo + 模块化单体。初期不拆微服务，通过版本化 REST API 通信。

本地版与云端版共享同一套核心业务和代码。云端版以本地版为基础，通过模块化增量接入管理端、登录认证及相应的存储适配；不为两种部署形态分别维护一套业务系统。以下云端能力均为规划，当前尚未实现。

## 技术栈
- Frontend：React + TypeScript + Vite + Tailwind CSS。
- Backend：Python + FastAPI + SQLAlchemy 2.x + Pydantic Settings + Alembic。
- Local DB：SQLite；Cloud DB：PostgreSQL。
- Tests：Pytest；前端可用 Vitest，关键流程后续用 Playwright。
- Deployment：Docker Compose。
- 计划集成：Trafilatura（文章提取）、spaCy（NLP）、textstat（可读性特征）、FSRS（复习）、浏览器 Web Speech API（TTS）。
- 已集成：ECDICT 本地 SQLite Provider。词库文件通过脚本导入并由 `YUELANE_ECDICT_PATH` 配置，不提交到仓库；无词库时回退到种子词典。
- Redis、Celery/RQ、对象存储和 AI Provider 在确有需求的阶段再加入。初始骨架不要安装全部计划依赖。

## 逻辑模块
- articles：文章元数据、导入、正文清洗、段落和句子。
- reader：阅读偏好、进度、会话和事件。
- vocabulary：Lexeme、WordSense、WordOccurrence、生词本。
- review：FSRS 卡片、计划和复习记录。
- assistance：TideFade 等级与决策记录。
- insights：TideMap、学习画像和独立阅读趋势。
- recommendations：ContextEcho、文章适配度。
- reading-integration：阅读模块通过服务层触发文章句子的语境索引与批量词义标注。
- ai：AI Gateway、模型 Provider、缓存、结构化输出。
- auth：按部署配置启用的登录认证及权限校验；首期不做完整账号体系。
- administration：未来云端的管理员功能及服务端授权；具体管理范围待确定。
- shared：配置、日志、错误处理和公共类型。

## Local Edition
单用户本地运行；SQLite、本地文件；基础阅读学习不依赖在线 LLM；可选接 Ollama、llama.cpp 或自定义在线 API。本地部署可以不启用登录与管理模块；是否启用以服务端配置为准。

当前文章库通过 `/api/v1/articles` 提供读本、搜索、筛选、导入和详情，并通过 `/api/v1/articles/{id}/progress` 与 `/api/v1/articles/{id}/bookmark` 分别保存阅读位置与收藏。SQLAlchemy 分别存储文章、段落与单用户阅读状态。阅读进度的定位包含段落序号和段内位置，便于在版心或字号变化后恢复。阅读设置保存在浏览器，朗读只选择设备提供的本地英语语音。

当前 API 面向回环地址上的单用户部署。云端版接入后需按服务端认证身份为阅读状态分配所有权，并区分共享读本与用户导入内容。

前端默认开发模式在 API 客户端注入内存 Mock，用于验证页面和交互。`dev:api` 与正式构建只访问真实 API。迁移创建生产数据结构，测试通过 Mock 验证精选响应，通过临时数据库验证实际导入和持久化。

发现页通过 `/api/v1/articles/discovery` 获取入口文章，通过列表接口按来源、主题、难度、阅读时长和分组查询。`/api/v1/articles/groups` 存储本地自定义分组。外刊更新读取部署配置中的 RSS 或 Atom 全文条目，并按原文链接去重。分组仅用于自定义文章，收藏覆盖两类文章。阅读状态记录最近阅读时间，用于选择未读完的文章。

## Cloud Edition（未来）
在共享核心业务之上，可增量启用登录认证、权限控制和管理员端，并切换为适合云端的数据库及文件存储。PostgreSQL 是现有云端数据库方案；Redis、后台任务、对象存储和 AI Gateway 等仅在实际需要时引入，不作为云端版的必需组件。公共文章/词典可共享；启用多用户时，个人生词本、进度、阅读事件、复习记录和画像必须隔离。

两种形态复用业务代码，通过配置和适配接口选择认证能力、数据库、文件存储及所需的外部服务。具体云端存储服务和管理员功能范围仍待确定。

### 登录与管理员端

- 服务端提供供前端读取的部署能力及认证状态：前端先判断服务端是否启用登录，再结合当前用户的认证状态，决定是否展示登录界面或进入应用。管理员入口也根据服务端能力和已验证的权限决定是否展示；不能仅凭前端配置或推测部署环境判断。
- 登录未启用时，本地用户可以按服务端配置进入基础应用；启用且需要登录时，未认证用户进入登录流程。状态尚未取得或请求失败时应显示加载或错误状态，不能把失败当成登录已禁用。
- 管理员端作为前端增量模块或入口接入，复用现有产品和设计规范；是否独立构建及具体页面待确定。展示入口只是用户体验：后端仍须对受保护接口验证身份、角色和资源权限；云端用户身份必须来自服务端验证，不能信任前端传入的用户 ID 或角色。
- 登录方式、会话机制、角色细分、公开注册策略及管理范围尚未确定；接口字段和路由不在此阶段预设。

## AI 与传统逻辑
传统程序负责分词、词形、词典、难度特征、FSRS、行为统计、权限、辅助状态机和推荐排序。LLM 负责语境释义、复杂词义判断、复杂句解释、分级改写和多文章观点分析。LLM 不控制关键业务状态；输出要校验、缓存、超时和降级。

## 学习功能增量

当前增量在既有模块化单体中加入四个能力，不引入微服务或新数据库：

- `algorithms/syntax.py`：无模型时的可解释句法结构启发式，输出主干、显式从句、关系树与语法说明。
- `algorithms/mirror.py`：本地简化、句段映射和数字事实校验；AI 输出只有通过来源句覆盖与数字校验后才被采用。
- `algorithms/perspective.py`：基于共同数字、重复主题词和措辞线索的观点比较，所有比较项携带原文证据。
- `algorithms/independence.py`：固定权重、可解释的个人独立性综合分，不承担考试评级。
- `providers/ai.py`：服务端 OpenAI 兼容 Provider。API Key 不进入浏览器；无配置或请求失败时保留本地能力。
- `services/analysis_store.py`：分析缓存与独立性评估持久化。

Local Edition 使用固定服务端学习者键 `local`。该键不是用户提交的身份，也不构成云端身份方案；启用多用户前必须由验证后的认证身份替换，并在所有私有数据查询中检查所有权。

自动建表仅用于 Local Edition 首次运行便利。Cloud Edition 和正式 schema 演进仍需通过 Alembic 管理。

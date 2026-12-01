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

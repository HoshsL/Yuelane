# 技术架构

## 总体方案
Web 前后端分离 + Monorepo + 模块化单体。初期不拆微服务，通过版本化 REST API 通信。

本地与托管模式共享同一套核心业务和代码。本地用多个档案划分进度，托管模式在同一用户模型上加凭据、会话、资源归属和管理员入口。部署选项与运行步骤见[部署说明](./DEPLOYMENT.md)。

## 技术栈
- Frontend：React + TypeScript + Vite + Tailwind CSS。
- Backend：Python + FastAPI + SQLAlchemy 2.x + Pydantic Settings + Alembic。
- Local DB：SQLite；Cloud DB：PostgreSQL。
- 验收：Pytest 覆盖 API 和学习算法，前端通过 TypeScript、Vite 构建和浏览器流程验证。
- Deployment：Docker Compose。
- 复习调度使用 FSRS，朗读使用浏览器 Web Speech API，文章适读特征由本地算法计算。
- 已集成：本地词典 Provider，三层叠加——手写种子义项、随仓库分发的两万高频词内置词典、可选的完整 ECDICT SQLite（`YUELANE_ECDICT_PATH`）。完整词库不提交到仓库，由脚本导入。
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
- users：本机多档案，作为共享核心的一部分。客户端以 `X-Yuelane-User` 指定档案，服务端校验后解析出 `user_id`，所有私有查询按它过滤。
- accounts：托管凭据和过期会话。本地档案无需账户凭据。
- administration：管理员账户能创建、启用或停用读者账户。账户所属资料按每次请求验证的会话隔离。
- shared：配置、日志、错误处理和公共类型。

## 代码目录

- 前端 `app` 组织页面入口、导航与应用外壳。`features` 按业务划分；句法、简化阅读、报道比较及独立阅读的组件位于 `features/labs`，分别嵌入训练、阅读与报告页面。
- 前端 `components` 保存跨功能复用的按钮、下拉框、弹窗、标签栏、站点标识和学习页布局。`lib` 保存 API 请求与跨页面数据访问逻辑。`styles` 将通用样式和各场景布局分开，视觉语义来自 `design-system/tokens.css`。
- 后端 `api/v1` 声明路由和请求入口，`api/dependencies.py` 解析本地档案或已认证会话。`services` 用验证后的用户 ID 编排业务，`repositories` 集中维护查询，`models` 和 Alembic 管理持久化结构。
- 后端 `algorithms` 计算阅读、复习与评估规则，`providers` 适配词典等外部数据来源，`schemas` 定义 API 数据契约。

## Local Edition
本地多档案运行。SQLite、本地文件和词典提供基础阅读学习；语境释义、简化阅读、报道比较、训练句法解读和报告解读使用已配置的 OpenAI 兼容接口。默认使用本地档案引导。

当前文章库通过 `/api/v1/articles` 提供读本、搜索、筛选、导入和详情，并通过 `/api/v1/articles/{id}/progress` 与 `/api/v1/articles/{id}/bookmark` 分别保存阅读位置与收藏。SQLAlchemy 分别存储文章、段落与单用户阅读状态。阅读进度的定位包含段落序号和段内位置，便于在版心或字号变化后恢复。阅读设置保存在浏览器，朗读只选择设备提供的本地英语语音。

公开网页链接通过 `/api/v1/integrations/articles/import-link` 导入。服务端只抓取公网 HTTP/HTTPS HTML，在实际连接和每次重定向时重新解析并校验目标地址，同时禁用环境代理；Trafilatura 负责从页面提取标题、作者和正文。连接、重定向和正文读取共享 10 秒截止时间，网页上限 2 MB，正文上限 12 万字符。成功后复用纯文本导入的文章清洗、段落生成、语境索引与词义标注流程。最终 URL 规范化后按可见范围去重；数据库用部分唯一索引分别约束公共文章和账户私有文章，避免跨账户泄露导入状态。引入 Trafilatura 是为了避免维护脆弱的站点级 HTML 规则，同时保持正文提取在本地完成，不依赖在线 AI。

本地默认通过回环地址访问。托管账户按服务端认证身份区分共享读本与个人文章、分组和阅读状态。

前端所有模式都只访问真实 API，不再内置示例数据；文章库为空时由空态引导用户导入或配置订阅源。迁移创建生产数据结构，后端测试使用内存或临时数据库验证接口与持久化。

发现页通过 `/api/v1/articles/discovery` 获取入口文章，通过列表接口按来源、主题、难度、阅读时长和分组查询。`/api/v1/articles/groups` 存储本地自定义分组。外刊更新读取部署配置中的 RSS 或 Atom 全文条目，并按原文链接去重；条目自带的封面图随文章保存，供发现页与最近阅读展示。分组仅用于自定义文章，收藏覆盖两类文章。阅读状态记录最近阅读时间，用于选择未读完的文章。

## 托管账户模式
托管模式启用登录认证、权限控制和管理员端。PostgreSQL 是托管数据库选项。正文存储在关系数据库，公共文章和词典可共享，个人文章、分组、生词本、进度、阅读事件、复习记录和评估按账户隔离。

两种形态复用业务代码，通过配置选择认证能力和数据库。外部接入占位接口的范围见[功能 API](./API.md)。

### 登录与管理员端

- 服务端提供供前端读取的部署能力及认证状态：前端先判断服务端是否启用登录，再结合当前用户的认证状态，决定是否展示登录界面或进入应用。管理员入口也根据服务端能力和已验证的权限决定是否展示；不能仅凭前端配置或推测部署环境判断。
- 登录未启用时，本地用户可以按服务端配置进入基础应用；启用且需要登录时，未认证用户进入登录流程。状态尚未取得或请求失败时应显示加载或错误状态，不能把失败当成登录已禁用。
- 管理端沿用应用组件和样式。服务端通过 HttpOnly Cookie 查找会话、验证账户状态和角色，再决定资源权限。账户由管理员创建。

## AI 与传统逻辑
传统程序负责分词、词形、词典、难度特征、FSRS、行为统计、权限、辅助状态机和推荐排序。LLM 负责语境释义、复杂词义判断、复杂句解释、分级改写和多文章观点分析。LLM 不控制关键业务状态；输出要校验、缓存、超时和降级。

## 学习功能增量

当前增量在既有模块化单体中加入四个能力，不引入微服务或新数据库：

- `algorithms/syntax.py`：本地依存句法结构与模型缺失时的启发式，输出主干、显式从句、关系树与语法说明；训练页再请求 AI 解读。
- `algorithms/mirror.py`：校验 AI 简化结果的来源句、语言与数字，失败时提示重试。
- 报道比较通过 AI 生成，服务端检查每条引用属于对应的输入报道。
- `algorithms/independence.py`：固定权重、可解释的个人独立性综合分，不承担考试评级。
- `providers/ai.py`：服务端 OpenAI 兼容 Provider。部署密钥可由环境配置；本地档案也可通过设置界面填写密钥。
- `services/analysis_store.py`：分析缓存与独立性评估持久化。

独立性评估和可核对练习均按当前档案或托管账户记录。托管模式的用户 ID 来自服务端会话。

自动建表仅用于 Local Edition 首次运行便利。Cloud Edition 和正式 schema 演进仍需通过 Alembic 管理。

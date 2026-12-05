# 架构与模块边界

阅澜是 React 前端与 FastAPI 后端组成的模块化单体。使用 SQLite 和本地档案保存数据。

## 代码组织

- 前端 `app/` 管理应用外壳、导航和外观；`features/` 按阅读、文章库、训练、报告等功能组织；`components/` 保存跨功能控件；`lib/` 提供 API 客户端和共享逻辑。
- 后端 `api/v1/` 处理 HTTP、身份和权限；`schemas/` 定义接口；`services/` 编排业务；`algorithms/` 实现计算；`models/`、`repositories/` 与 Alembic 管理数据；`providers/` 封装词典和 AI 服务。
- 外部文本和 AI 输出均不可信，服务端负责校验。AI 不直接决定权限或关键学习状态。

## 数据归属和隔离

文章和词典可共享。文章 URL 用于去重。收藏、阅读进度、导入文章、分组、学习事件、词汇掌握度、复习记录、练习和报告属于用户私有数据。

`Lexeme` 关联多个 `WordSense`，学习进度和复习卡按具体义项维护。`analysis_cache` 保存可复用的句法结果，AI 简化和训练解读不写入共享缓存。`independence_assessment` 属于个人记录。`reading_sessions` 按用户、文章和读者本地日期累计阅读时间。

## 阅读与学习模块契约

- 文章主键为整数，`Article.uid` 为跨模块 UUID；句子没有独立表，句子 UUID 根据文章 UUID、段落序号和句序号稳定派生。段落使用从 0 开始的序号。
- `/articles/{id}` 使用整数 ID；`sense-marks`、`paragraph-events` 和 `tide-map` 接收文章 UUID。义项出现位置的偏移相对句子文本。文章和句子的跨模块引用不使用外键，文章删除后用户词义掌握记录保留。
- 文章入库由 `reading_integration.index_article_sentences()` 建立语境索引；打开旧文章时可补充索引和标注。前端读取文章标记，不负责批量建索引。
- 段落事件支持进入、退出、查词、解释请求和重复阅读；退出事件需要停留秒数，过短和异常停留不计入有效时长。练习由服务端判分并记录首次结果。
- 词典按手写种子、内置 ECDICT 子集、可选完整 ECDICT 的顺序查找；语境证据不足时不应猜测词义。掌握事件的低置信度不应被解释为答错。

历史 `/labs` 路径是兼容 API，产品入口分布在阅读、训练和报告。接口字段以运行中的 OpenAPI 和 [API 约定](API.md) 为准；算法细节见 [算法](ALGORITHM.md)。

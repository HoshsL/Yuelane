# 核心数据模型（概念设计）

首轮 scaffold 不要求创建所有表，先建立清晰模块边界。

## 公共数据
- Article：来源、标题、作者、发布时间、正文、语言、难度特征、封面图地址；本地主键为整数，另有一个 `uid`（UUID）供差异化模块引用。
- 文章 `original_url` 不使用全局唯一约束。公共文章按 URL 全局去重，账户私有文章按 `(owner_id, original_url)` 去重，软删除记录不占用唯一键。
- Paragraph / Sentence：文章结构、序号、文本和字符位置。
- Lexeme：词形、lemma、词性等。
- WordSense：具体词义，关联 Lexeme。
- WordOccurrence：词义在文章句子中的出现位置；文章与句子引用使用 UUID。
- ArticleAnalysis / AIAnalysisCache：可复用分析结果。

## 用户私有数据
- User：启用认证或多用户能力时的用户身份；本地单用户形态的身份表示方式待设计。
- UserArticle：收藏、导入或阅读关系。
- UserSenseMastery：用户对 WordSense 的掌握状态。
- ReadingSession / ReadingEvent：阅读会话和查词、解析、曝光、重复阅读等事件。
- ReviewCard / ReviewLog：用户词义对应的 FSRS 状态和复习历史。
- AssistanceRecord：TideFade 等级、原因和时间。
- LearningProfile：用户画像和统计指标。

## 关键关系与隔离
- Lexeme 1:N WordSense。
- Article 1:N Paragraph；Paragraph 1:N Sentence。
- WordSense 1:N WordOccurrence。
- 文章、句子、段落外部引用统一使用 UUID；差异化模块不声明指向阅读模块的外键。
- 文章的 UUID 存在 `articles.uid`；句子没有独立表，其 UUID 由文章 `uid` 与段落序号、句序号派生，见[差异化模块对接说明](./INTEGRATION.md)。
- 用户的掌握度和复习卡片必须关联具体 WordSense，而不只是单词拼写。
- 公共文章、词典和可复用分析可共享；生词本、掌握度、阅读进度、事件、复习记录和画像是私有数据。
- 启用认证或多用户隔离时，私有数据访问和管理员操作都要由服务端验证身份并检查权限及所有权，不能信任前端传入的 user_id 或角色。

## 当前功能表

本轮实现先落两张支撑表，避免把演示结果写入公共内容表：

- `analysis_cache`：以 `feature + content_hash` 保存 SyntaxLab、MirrorRead、Perspective 的结构化结果和 Provider 标识。相同输入在本地复用缓存；公共内容与用户学习数据尚未接入此表。
- `independence_assessment`：保存本地学习者的原始五项指标、综合分、能力状态、维度说明、时间和备注。`learner_key` 当前固定为服务端常量 `local`。

`independence_assessment` 属于私有学习数据。未来启用账户后，应将其关联到验证后的用户身份，禁止客户端指定 `learner_key`。

## 复习与阅读时长

- `review_cards`：一个学习者为一条词义建立的复习卡片，保存 FSRS 的稳定性、难度、到期时间、复习次数与失误次数。`article_id` 存 UUID，`article_ref` 存阅读模块的整数主键，两者都不是外键——卡片属于学习者，删除文章不删除卡片。`source_title` 与 `context` 冗余保存，用于在生词本里还原出处与原文语境。
- `review_logs`：每次评分一行，记录评分、评分前后的状态、间隔、稳定性与难度，以及调度理由。卡片状态可由日志重算。
- `reading_sessions`：按 `(用户, 文章, 本地日期)` 累计的阅读秒数。日期由客户端提供，因为服务端无法得知阅读者的时区，而学习日历只有按本地日期统计才有意义。

三者都属于私有学习数据，`user_id` 在本地版固定为服务端常量。

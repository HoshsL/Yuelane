# 开发路线与验收

## Phase 0 — Repository Foundation
- Monorepo 骨架、前端壳页面、后端 health endpoint。
- SQLite 默认配置、环境变量模板、Docker Compose。
- README、基础测试、目录说明。
- 不实现完整业务功能。

## Phase 1 — Core MVP（进行中）

> 状态说明：Phase 0 仍是基础交付。用户明确请求后，SyntaxLab、MirrorRead、Perspective 与 Independence Index 已作为跨阶段功能增量先行实现；这不代表 Phase 1 阅读器与词汇闭环已经完成。

## Phase 1 — Core MVP
文章导入、阅读器、划词词典、生词本、进度、难度、FSRS、TTS。验收：不配置 API Key 也能完成基础阅读学习闭环。

当前本地版提供纯文本导入和分组、可配置的外刊全文订阅源、文章组合筛选、收藏、续读、专注阅读器及设备英语朗读。新的数据库不含预置文章。阅读器支持点词查义：词典命中的词直接给出义项，未收录的词由学习者自己写释义后收进生词本。

生词本、复习会话和学习报告已接入后端存储。收词建立复习卡片，评分按 FSRS 排期，阅读时长按本地日期累加；三者共用同一份学习数据，不再有演示分支。

差异化功能已接入阅读与复习：正文按辅助等级退潮，段落行为汇总为潮汐图，复习时优先展示该词在别处的语境。自动难度评估仍属待实现范围，文章难度目前取导入或订阅配置中的标注值。

## Phase 2 — Differentiation
LexiDNA、TideFade、TideMap、ContextEcho、SyntaxLab。验收：可操作、有持久化、有算法说明和测试。

## Phase 3 — Deployment and multi-user
用户档案已在共享核心中实现（本地多分区）。此阶段增量接入登录认证、前端管理员模块和服务端权限隔离；前端根据后端能力及认证状态决定登录入口；适配云端数据库和文件存储。AI Gateway 与异步任务按实际需求引入。验收应覆盖登录启用 / 禁用及状态获取失败，并验证服务端对管理员操作和用户私有数据的权限控制。

## Phase 4 — Advanced and evaluation
MirrorRead、Perspective、Independence Index、用户测试、性能优化和演示材料。

## 待实测指标
阅读中断、每千词查词次数、无辅助理解正确率、1/7/30 天词义复测、陌生语境迁移、API 成功率/P95、AI 降级率、全新环境启动和备份恢复成功率。以上是建议指标，不代表已有测试结果。

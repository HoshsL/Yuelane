# 决策记录

## 当前已确定或推荐

本节同时记录现行约定和推荐方向；实现状态以代码及[路线图](./ROADMAP.md)为准，未确认事项见下节。
- 产品名称：阅澜 Yuelane；Slogan：Read beyond the words.
- 本地优先、AI 可插拔，目标是培养独立阅读能力。
- React + TypeScript + Vite；Python + FastAPI。
- SQLAlchemy + Alembic；本地 SQLite；云端 PostgreSQL。
- Monorepo + 模块化单体，初期不使用微服务。
- 云端版在本地版共享核心业务的基础上模块化增量接入管理员端和登录能力，并通过存储适配支持不同部署环境；前端根据服务端能力与认证状态决定是否展示登录界面。
- 初期交付 Web + FastAPI + Docker Compose；Tauri 桌面端后续评估。
- 现行设计参考使用开放书页与海浪结合、无外框的 [logo.svg](../design-system/logo.svg)；最终确认及正式授权仍待明确。
- 差异化模块中的 `article_id`、`sentence_id`、`paragraph_id` 使用 UUID。
- 阅读模块在服务端触发语境索引与词义标注；前端只读取标注和候选结果。
- LexiDNA 接入本地 ECDICT SQLite Provider，词库文件不进入版本控制；无词库的开发环境回退到种子词典。

## 尚未最终确定
- 比赛对技术栈、许可证、部署和演示的限制。
- 外刊来源、全文展示范围、版权和授权策略。
- 首期是否公开注册。
- 登录方式与会话机制、管理员角色及管理范围、管理员端是否独立构建、具体云端存储服务。
- AI 是平台统一提供、自带 API Key，还是两者并行。
- 是否要求完全离线及最低硬件配置。
- 最终 Logo、字体授权和正式设计资产。

Codex 不得把待确认事项写成既定事实。遇到影响架构的选择，优先采用简单、可逆的方案，并在报告中列出假设。

# API 约定

启动后端后访问 `/docs` 查看由代码生成的接口、字段和响应结构。API 基础路径为 `/api/v1`，数据通常为 JSON。

## 身份和错误

本地模式通过 `X-Yuelane-User` 选择已有档案；托管模式使用服务端验证的会话 Cookie，忽略客户端提供的档案身份。`GET /deployment` 返回认证与管理能力；`POST /auth/session` 和 `DELETE /auth/session` 分别登录、退出。管理员账户接口由服务端校验权限。

业务错误通常返回 `{ "detail": { "code": "...", "message": "..." } }`。外部服务不可用时，相关 AI 功能返回可解释的错误，不编造结果。

## 跨模块标识

文章详情、收藏和进度使用整数 ID；词义标记、段落事件和潮汐图接口使用文章详情中的 `uid`（UUID）。句子 UUID 和段落序号的关系见 [架构](ARCHITECTURE.md)。

## 关键流程

- `POST /integrations/articles/import-link` 导入公开网页。服务端限制公网 HTTP/HTTPS 目标，在实际连接及重定向时检查地址，并限制时间与响应大小。
- `POST /practice/sessions` 创建无辅助阅读、陌生语境或延迟复测，`POST /practice/sessions/{id}/answers` 提交选项；答案和原句证据在服务端判分后返回。无合适题目时返回空结果，重复提交返回已记录结果。
- `POST /labs/syntax/analyze` 可运行本地句法分析；训练解读通过 `require_ai` 请求 AI。`POST /labs/mirror/read` 生成简化文章并验证句子覆盖和数字。
- `POST /insights/ai-summary` 使用近 30 天学习记录生成解读并返回统计依据；无活动返回 422，AI 不可用返回 503。`today` 和 `offset_minutes` 可指定读者本地日期和时区。
- `GET /backups/personal` 导出当前档案的个人数据，不含登录凭据或 AI 设置；这不是数据库恢复接口。

阅读、词义、掌握度和复习等接口的完整参数以 OpenAPI 为准。算法及其局限见 [算法说明](ALGORITHM.md)。

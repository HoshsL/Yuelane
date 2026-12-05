# AI 辅助代码审查

该 GitHub Actions 工作流与产品中的 AI 功能相互独立。PR 首次触发 CI 时，会使用配置的 OpenAI 兼容 Chat Completions 服务审查可获取的变更并发布评论型 Review；后续提交只运行 CI，不自动重复审查。维护者可以手动运行工作流重审，AI 不会自动批准或修改代码。

## 配置

工作流需存在于默认分支。在 GitHub Actions 设置以下项目：

| 类型 | 名称 | 用途 |
| --- | --- | --- |
| Secret | `AI_REVIEW_API_KEY` | 服务商密钥。 |
| Variable | `AI_REVIEW_BASE_URL` | HTTPS 基础地址，不包含密钥、查询参数或 `/chat/completions`。 |
| Variable | `AI_REVIEW_MODEL` | 服务商模型名。 |
| Variable | `AI_REVIEW_TOKEN_PARAMETER` | 可选，默认 `max_tokens`。 |
| Variable | `AI_REVIEW_MAX_OUTPUT_TOKENS` | 可选，默认 16384，范围 1–65536。 |

接口需要 Bearer 认证及非流式 Chat Completions 响应。手动重审在 Actions 的 **AI PR Review** 中输入 PR 编号，需要仓库写入权限。工作流有隐藏标记用于识别已审查 PR；审查不完整时不会自动重试，需要手动重审。

## 数据与权限

审查读取可信默认分支的脚本，通过 GitHub API 获取 PR 文本补丁，不检出或运行 PR 代码。会向所选 AI 服务发送 `AGENTS.md`、PR 编号、提交 SHA、文件路径、文本补丁及省略统计；不发送 PR 标题或描述。密钥仅用于请求认证。补丁有文件和字节上限；敏感路径过滤不能识别普通文件中的所有秘密，提交前仍需自行检查。PR 更新时过期结果不会发布，但已经发出的请求和费用无法撤销。

结果可能不完整，也不能代替测试或人工审查。PR 有冲突、GitHub 跳过工作流或提交无法唯一匹配时，自动审查可能不运行。工作流权限和实际状态以 `.github/workflows/ai-review.yml` 为准。

本地运行 `python -m unittest discover -s scripts/tests -v` 检查脚本；测试使用模拟响应，不会验证实际服务商连接。

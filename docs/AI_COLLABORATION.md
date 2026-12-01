# AI 辅助代码审查

PR 创建后首次触发 CI 时，GitHub Actions 通过配置的 OpenAI 兼容 Chat Completions 接口自动审查一次，审查 PR 全部可获取的变更。同一 PR 之后追加的提交不再触发审查：只要该 PR 已有一条本工作流发布的 Review，后续 CI 运行就会直接跳过，既不调用模型也不新增评论。需要重新审查时手动运行工作流。结果写入运行摘要，并以 COMMENT 类型 Review 提交至 PR，不会自动批准或修改代码。目标分支推送不触发 AI 审查。它与阅澜产品中的 AI 功能相互独立，应用运行不需要配置此接口。

审查提示要求模型优先报告最多 5 条具体问题，控制正文长度并避免重复代码。结果按 Markdown 展示；正文超过 6000 字节时会截断并标记审查不完整。此展示上限独立于模型输出 Token 上限，不限制模型的思考过程。

CI 对推送中每个提交分别执行前端构建、后端测试和审查脚本测试，PR 新建、更新、重新打开时还会检查合并结果；CI 本身不调用 AI。AI 在 PR 的 CI 被请求时独立启动，并确认 PR 仍处于对应提交。PR 更新仍会照常触发 CI，但审查查询到已有 Review 后即跳过，因此追加提交不会产生新的审查或费用。已有 PR 的来源分支更新可能同时触发 push 和 PR 两次 CI，但只有 PR CI 会触发 AI 审查。单次推送超过 GitHub Actions 的 256 项矩阵限制时，CI 会失败并提示分批推送。

## 准备工作

1. 将工作流、脚本及其文档提交到仓库默认分支。GitHub 只会显示默认分支上已存在的手动触发工作流。
2. 在 GitHub 仓库的 **Settings → Secrets and variables → Actions** 中，添加 Repository secret：

   | Secret | 说明 |
   | --- | --- |
   | `AI_REVIEW_API_KEY` | 所选服务商的 API 密钥，只用于请求头。 |

3. 在同一页面的 **Variables** 中添加 Repository variables：

   | Variable | 说明 |
   | --- | --- |
   | `AI_REVIEW_BASE_URL` | 服务商的 HTTPS API 基础地址，不包含密钥、查询参数或 `/chat/completions`。例如服务商要求的基础地址为 `https://api.example.com/v1` 时，实际请求发往 `https://api.example.com/v1/chat/completions`。 |
   | `AI_REVIEW_MODEL` | 服务商支持的模型名称。 |
   | `AI_REVIEW_TOKEN_PARAMETER` | 可选；输出长度参数名，默认 `max_tokens`。若模型只接受 `max_completion_tokens`，设置为该值。 |
   | `AI_REVIEW_MAX_OUTPUT_TOKENS` | 可选；输出 Token 上限，默认 `16384`，允许 `1` 至 `65536`，实际值还需符合所选模型的限制。思考模式下思考内容和审查正文可能共用此额度。 |

基础地址和模型以所选服务商的文档为准。接口需接受 Bearer 认证及非流式 Chat Completions 请求，并返回 `choices[0].message.content` 文本；仅提供其他接口格式或要求额外认证请求头的服务商不能直接使用此工作流。不要把密钥写进变量、URL、代码或 Issue。

### DeepSeek 接入示例

在 [DeepSeek 开放平台](https://platform.deepseek.com/)创建 API Key 并确认账户有可用额度，然后配置：

| 类型 | 名称 | 值 |
| --- | --- | --- |
| Secret | `AI_REVIEW_API_KEY` | DeepSeek 平台生成的 API Key |
| Variable | `AI_REVIEW_BASE_URL` | `https://api.deepseek.com` |
| Variable | `AI_REVIEW_MODEL` | `deepseek-flash` |
| Variable（可选） | `AI_REVIEW_MAX_OUTPUT_TOKENS` | `16384` |

`AI_REVIEW_TOKEN_PARAMETER` 无需设置，工作流默认使用 `max_tokens`。根据 [DeepSeek 接入文档](https://api-docs.deepseek.com/)，`deepseek-flash` 当前对应 DeepSeek-V4.1-Flash-1017；该名称指向服务商提供的当前版本，并非固定版本号。

DeepSeek 默认开启思考模式，思考和最终答复共享输出额度。可根据模型支持的范围和费用预算调整上限；复杂 PR 仍可能耗尽额度或超时，如果结果被截断，可将 PR 拆小后重试。具体模型行为与费用以服务商文档为准。

## 使用

1. 确认 PR 变更可以自动发送给所选外部 AI 服务商，并留意数据处理方式与费用。
2. PR 创建并触发首次 CI 后，在 PR Review 或 **Actions → AI PR Review → Summary** 查看结果；AI 不等待 CI 完成。之后的推送只触发 CI，不再产生审查。外部贡献者的 CI 可能需要维护者先批准运行。
   GitHub 不会为存在合并冲突的 PR 运行 `pull_request` 工作流，因此此类新 PR 不会通过 PR CI 自动触发审查；可解决冲突后重试，或由维护者手动运行。含 GitHub 跳过标记的提交也可能不触发 CI。见 [GitHub 工作流触发说明](https://docs.github.com/en/actions/how-tos/troubleshoot-workflows)。
3. 也可在 **Actions → AI PR Review → Run workflow** 中选择默认分支并输入 PR 编号手动重跑；手动运行需要仓库写入权限，并且不受「已审查」限制，会重新审查完整 PR，每次成功运行新增一条评论型 Review。
4. 人工验证建议，并按正常流程决定是否合并。AI 的检查不是测试、安全审计或设计验收的替代品；审查仅包含提供的上下文，不能据此认定未提供的设计资料已被核对。

## 数据与权限

- 审查工作流只检出默认分支的可信代码，通过 GitHub API 定位 PR 并读取变更，不读取 CI 产物，也不检出或执行 PR 的代码。GitHub token 权限为 `contents: read` 和 `pull-requests: write`，后者用于提交评论型 Review。
- 自动审查依赖默认分支上的 CI 和 AI 工作流；按运行元数据匹配开放 PR 和提交。无法唯一匹配或版本已更新时不会猜测，需查看运行日志或手动重跑。若 PR 审查期间再次更新，仅保留摘要，不发布过期 Review。
- 每条由本工作流发布的 Review 末尾带一个隐藏标记，脚本据此判断该 PR 是否已经审查过；作者是机器人的未标记 Review 不算数。自动触发时一旦发现标记就直接跳过，不读取变更、不调用模型、不新增评论。手动触发不检查该标记。
- 审查正文被截断或补丁不完整时仍会写入标记并注明「本次审查不完整」，之后的推送不会自动重试；需要重审请手动运行工作流。
- 首次审查期间如果又推送了提交，已经发给服务商的请求无法撤销，API 调用与费用照常产生；这轮结果会因提交已变化而被丢弃。
- 向配置的 AI API 发送默认分支的 `AGENTS.md`、PR 编号、Head / Base SHA、变更文件路径与文本补丁，以及省略统计；不发送 PR 标题或描述。API 密钥只作为认证请求头，不作为模型输入。
- 最多获取前 100 个变更文件，最多提交 50 个文件、共 80,000 字节的补丁，每个文件最多 12,000 字节；无文本补丁的文件、超限文件和本脚本识别的截断会计入摘要。GitHub API 对大文件也可能不提供完整补丁，审查时仍需查看原始 PR。`AGENTS.md` 最多发送 12,000 字节。
- `.env*`、部分凭据目录和常见私钥文件名会被跳过，包括重命名前或重命名后的路径。此过滤不能识别所有敏感信息：普通代码、注释和文档中的密钥或私有数据仍可能随补丁发送，运行前必须人工检查。
- 工作流不会跟随 API 重定向。PR 内容和 AI 返回均视为不可信数据；展示时转义 HTML、禁用 Markdown 图片嵌入和用户提及，AI 建议不会自动执行。

## 本地检查

脚本只依赖 Python 标准库。仓库根目录运行：

```shell
python -m unittest discover -s scripts/tests -v
```

测试使用模拟的 GitHub 和 AI 响应，不会调用外部服务。实际服务联通性需要配置所选服务商并在 GitHub Actions 中运行工作流后验证。

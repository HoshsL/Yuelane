# 学习功能 API

所有路径以 `/api/v1` 为前缀。请求和响应均为 JSON。当前接口服务 Local Edition，不使用客户端提交的用户 ID。

## SyntaxLab

`POST /labs/syntax/analyze`

```json
{
  "sentence": "Although attention is scarce, sustained practice shapes focus."
}
```

响应包含：

- `main_clause`：提取出的主干。
- `spans`：带字符偏移的 `main` / `modifier` / `connector` 标记。
- `clauses`：可逐层折叠的显式从句。
- `dependencies`：主要谓语、主语、后续成分与修饰关系。
- `grammar_notes`：中文语法说明和原句证据。
- `provider`、`analysis_mode`、`confidence`：分析来源与置信度。

本地分析模式为启发式，不等同于完整依存句法模型。配置 AI Provider 时，可将忠实中文翻译补充到 `translation`，结构结果仍由本地算法产生。

## MirrorRead

`POST /labs/mirror/read`

```json
{
  "title": "Article title",
  "text": "Full English article text.",
  "target_level": "B1"
}
```

`target_level` 支持 `A2`、`B1`、`B2`。响应中的 `mappings` 保持来源句与简化句的一一对应，`fact_check` 报告来源数字、简化数字、句段覆盖率与数字是否完整保留。

`generated` 始终为 `true`，表示简化文本属于生成内容。无 AI 配置时，`provider` 为 `local-rule-based`；AI 输出校验失败时，响应保留 `warning` 并使用本地结果。

## Perspective

`POST /labs/perspective/compare`

```json
{
  "event": "Shared event",
  "reports": [
    {
      "id": "report-1",
      "source": "Source A",
      "title": "Title A",
      "text": "Report text A.",
      "url": "https://example.com/a"
    },
    {
      "id": "report-2",
      "source": "Source B",
      "title": "Title B",
      "text": "Report text B.",
      "url": null
    }
  ]
}
```

接口接受 2–8 篇报道且要求 `id` 唯一。`common_facts` 和 `differences` 中每项都包含 `evidence`；证据包含报告 ID、来源、标题、原文引句和可选 URL。

## Independence Index

`POST /labs/independence/assess`

```json
{
  "metrics": {
    "unaided_accuracy": 72,
    "vocabulary_coverage": 80,
    "reading_speed_wpm": 150,
    "transfer_accuracy": 65,
    "assistance_dependency": 40
  },
  "note": "Optional context"
}
```

响应保存综合分、能力状态和五个维度的原始值、得分、权重与说明。

`GET /labs/independence/history?limit=12`

返回当前本地学习者的评估记录，按时间升序排列。`limit` 范围为 1–52。

## 能力

`GET /labs/capabilities`

返回四个功能是否可用以及服务端是否配置 AI。前端只读取能力状态；密钥和 Provider 详情不返回。

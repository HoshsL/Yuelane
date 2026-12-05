# 功能 API

## 部署状态与账户

- `GET /api/v1/deployment` 提供登录要求、已验证的账户以及管理权限。
- `POST /api/v1/auth/session` 接受 `{handle,password}`，登录成功后写入 HttpOnly 会话 Cookie。 `DELETE /api/v1/auth/session` 撤销当前会话。
- `GET/POST /api/v1/admin/accounts` 查询和创建读者账户。 `PATCH /api/v1/admin/accounts/{user_id}` 接受 `{active}`，用于启用或停用。三个操作均由服务端验证管理员权限。

## 外部能力契约

`POST /insights/ai-summary` 根据已认证档案最近 30 天的阅读、收词和复习汇总生成 AI 解读，返回原始统计依据。没有活动时返回 `422`；未配置或无法调用 AI 时返回 `503`。客户端可使用 `today` 与 `offset_minutes` 指定本地日期和时区偏移。

网页链接导入和文章来源预览已接入。AI 语境解释使用当前档案或服务端配置的 AI 服务；未配置、请求失败或返回格式无效时返回 `503` 和结构化错误。URL 参数接受 HTTP 或 HTTPS。

| 路径（均为 `POST`） | 请求 | 成功响应 |
| --- | --- | --- |
| `/api/v1/integrations/articles/import-link` | `{url,topic?}` | `201` 与标准文章详情 |
| `/api/v1/integrations/sources/preview` | `{url}` | `{url,source,topic,difficulty}` |
| `/api/v1/integrations/ai/context-explanation` | `{sentence,surface,sense_key?}` | `{gloss,explanation,example?}` |

### 网页链接导入

`topic` 可选，取值为 `science`、`economy`、`culture`、`society`、`technology` 或 `uncategorized`，默认 `uncategorized`。

```json
{ "url": "https://example.org/article", "topic": "society" }
```

服务端只抓取公网 HTTP/HTTPS HTML，拒绝本机、内网、链路本地与保留地址，并在每次实际连接和每一跳重定向时重新校验解析地址。连接、重定向和正文读取共享 10 秒截止时间，网页上限 2 MB，提取正文上限 12 万字符。成功后复用纯文本导入的文章清洗、段落生成、语境索引与词义标注流程。

最终重定向 URL 会统一主机大小写、移除默认端口、片段和冗余尾斜杠后作为文章 `original_url`。同一规范化 URL 在当前用户可见的文章库中已存在时返回 `409 article_already_imported`；云模式不同账户可以各自保存同一来源。

| 错误码 | HTTP | 含义 |
| --- | --- | --- |
| `article_link_invalid` | 422 | 不是有效的公开网页链接 |
| `article_link_blocked` | 422 | 目标是本机、内网或保留地址 |
| `article_link_unreachable` | 502 | 域名无法解析或网页无法访问 |
| `article_link_timeout` | 504 | 抓取超过 10 秒总时限 |
| `article_link_content_type` | 422 | 响应不是 HTML 网页 |
| `article_link_too_large` | 413 | 网页超过 2 MB |
| `article_text_too_large` | 413 | 提取正文超过 12 万字符 |
| `article_extraction_failed` | 422 / 502 | 未识别出正文或正文解析失败 |
| `article_already_imported` | 409 | 规范化最终 URL 已在当前可见文章库中 |

阅读器内的句子结构使用 `POST /api/v1/labs/syntax/analyze`，传入 `local_only: true` 时直接运行本地规则。

## 阅读练习

| 方法 | 路径 | 说明 |
| --- | --- | --- |
| `POST` | `/api/v1/practice/sessions` | 提交 `{"kind":"reading"}`、`transfer` 或 `retention`。返回尚未作答的练习和可选项。缺少合适语料或未到复测日时返回 `null`。 |
| `POST` | `/api/v1/practice/sessions/{id}/answers` | 提交当前练习的零起始选项序号 `{"selections":[0,2]}`。返回分数、正确选项和原句证据。重复提交返回首次判分结果。 |
| `GET` | `/api/v1/practice/history` | 返回当前档案最近 100 次完成记录，包含练习类型、复测天数、正确题数和总题数。 |

本文覆盖句子结构、简化阅读、报道比较、独立阅读记录，以及 TideFade、TideMap、LexiDNA、ContextEcho 的接口。客户端不传用户 ID。

版本：`v0.1`
基础路径：`/api/v1`

## 通用约定

- 请求与响应为 `application/json`，字段使用 `snake_case`。
- 时间使用 ISO 8601 UTC 字符串，例如 `2026-12-01T12:00:00Z`。
- 失败响应沿用 FastAPI 的 `detail` 结构，并携带稳定错误码：

```json
{ "detail": { "code": "word_sense_not_found", "message": "词义不存在" } }
```

- 本地版可使用多个档案，客户端通过 `X-Yuelane-User` 选择已存在的档案；托管模式使用服务端验证的会话身份，不信任该请求头。

## 与基础功能模块的边界

| 数据 | 归属 |
| --- | --- |
| 文章、段落、句子 | 阅读模块 |
| 词义、义项出现位置、掌握度、辅助等级 | 差异化模块 |
| 阅读器渲染与划词交互 | 前端 |

`WordOccurrence` 只保存 `article_id` 与 `sentence_id` UUID，不声明外键，本模块不创建或删除文章。阅读模块删除文章后，本模块的义项记录仍然保留，因为掌握度属于用户而不属于文章。

`sense-marks` 只返回**已记录**的义项出现位置。阅读器打开文章时应先调用 `resolve`（用户划词时）或由阅读模块批量提交已判定的义项，再由本接口取回标记。

## 阅读、训练与报告

句子结构接口的 `local_only` 用于阅读器本地分析；训练页传入 `require_ai: true`，在本地依存结构之外请求中文翻译和结构解读，AI 不可用时返回 `503`。

### SyntaxLab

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
- `sentences`：多句输入时每句话各自的结构、主干、从句与依存关系。
- `provider`、`analysis_mode`、`confidence`：分析来源与置信度。

默认使用 spaCy `en_core_web_sm` 依存句法分析。模型不可用时才回退到启发式规则；响应中的 `provider` 会明确区分 `spacy-en-core-web-sm` 与 `local-heuristic`。配置 AI Provider 时，可将忠实中文翻译补充到 `translation`，核心结构仍来自本地句法分析。

### MirrorRead

`POST /labs/mirror/read`

```json
{
  "title": "Article title",
  "text": "Full English article text.",
  "target_level": "B1"
}
```

`target_level` 支持 `A2`、`B1`、`B2`。响应中的 `mappings` 保持来源句与简化句的一一对应，`fact_check` 报告来源数字、简化数字、句段覆盖率与数字是否完整保留。

简化阅读需要 AI 服务；未配置、服务失败或输出未通过来源句与数字校验时返回 `503`，不生成本地替代结果。

### Perspective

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

### Independence Index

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

### 能力

`GET /labs/capabilities`

返回四个功能是否可用以及服务端是否配置 AI。前端只读取能力状态；密钥和 Provider 详情不返回。

## 词义判定

### `POST /lexicon/resolve`

判定一个词形在给定句子中使用的是哪个义项。

请求：

```json
{
  "sentence": "The report must address the problem of noise.",
  "surface": "address",
  "article_id": "11111111-1111-4111-8111-111111111111",
  "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10"
}
```

`article_id` 与 `sentence_id` 可选，仅用于调用方关联，不参与判定。

响应：

```json
{
  "surface": "address",
  "lemma": "address",
  "chosen_sense_key": "address#v#deal_with",
  "confidence": 0.85,
  "ambiguous": false,
  "reason": "命中 2 条线索，优于次选 0 条",
  "word_sense_id": 12,
  "kept": true,
  "candidates": [
    {
      "sense_key": "address#v#deal_with",
      "pos": "v",
      "definition_zh": "处理；应对",
      "definition_en": "to deal with a problem or issue",
      "hits": 2,
      "confidence": 0.85
    }
  ]
}
```

`ambiguous` 为 `true` 时 `chosen_sense_key` 为 `null`、`confidence` 为 `0`，表示没有足够证据。调用方应展示候选供用户选择，不得把歧义当作错误答案，也不得据此更新掌握度。

`word_sense_id` 与 `kept` 描述该义项在本地库中的状态：义项尚未入库时前者为 `null`；后者表示该义项是否已有一张复习卡片，即是否已在生词本中。

### `GET /lexicon/entries`

列出当前 Provider 提供的有界词典条目，用于调试与人工确认。响应包含 `sense_key`、`lemma`、`pos`、释义和 `cues`，不返回无意义的占位命中数或置信度。

### `POST /lexicon/annotate`

一次标注多句：返回词典能命中的每个词及其判定结果。`persist` 为 `true` 时，只把高置信度且非歧义的结果写入义项出现位置。

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "persist": true,
  "min_confidence": 0.5,
  "sentences": [{ "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10", "text": "We must address the problem quickly." }]
}
```

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "annotations": [
    {
      "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
      "surface": "address",
      "lemma": "address",
      "start_offset": 8,
      "end_offset": 15,
      "sense_key": "address#v#deal_with",
      "confidence": 0.7,
      "ambiguous": false,
      "reason": "命中 1 条线索，优于次选 0 条"
    }
  ],
  "persisted": 1
}
```

词典未收录的词不会出现在结果中，避免用未解析的标记淹没阅读器。歧义项 `sense_key` 为 `null`，且不会因 `persist` 入库。

## 义项出现位置

### `POST /lexicon/occurrences`

记录「某个句子使用了某个义项」。相同句子、相同起始位置、相同义项重复提交时返回已有记录。

请求：

```json
{
  "sense_key": "address#v#deal_with",
  "article_id": "11111111-1111-4111-8111-111111111111",
  "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
  "surface": "address",
  "start_offset": 12,
  "end_offset": 19,
  "confidence": 0.85
}
```

`start_offset` 与 `end_offset` 相对所属句子文本。响应为 `201`：

```json
{
  "id": 7,
  "word_sense_id": 2,
  "sense_key": "address#v#deal_with",
  "article_id": "11111111-1111-4111-8111-111111111111",
  "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
  "surface": "address",
  "start_offset": 12,
  "end_offset": 19,
  "confidence": 0.85
}
```

`sense_key` 不在本地词典中时返回 `422`，错误码 `sense_key_unknown`。

### `GET /lexicon/senses/{sense_id}`

返回单个义项及其词形信息。

## 辅助等级

### `GET /articles/{article_id}/sense-marks`

一次返回某篇文章中所有已记录义项的出现位置与当前辅助等级，阅读器据此渲染。

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "marks": [
    {
      "occurrence_id": 7,
      "word_sense_id": 2,
      "sense_key": "address#v#deal_with",
      "lemma": "address",
      "surface": "address",
      "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
      "start_offset": 12,
      "end_offset": 19,
      "level": 1,
      "level_label": "简短提示",
      "hint": "处理；应对",
      "state": "learning"
    }
  ],
  "level_counts": { "0": 0, "1": 1, "2": 0, "3": 0 }
}
```

`hint` 仅在等级 `0` 与 `1` 时返回；等级 `2` 与 `3` 为 `null`，避免前端把释义泄露到本应退潮的位置。

### `POST /mastery/events`

掌握度事件的唯一写入口。

```json
{
  "word_sense_id": 2,
  "event_type": "transfer_correct",
  "confidence": 0.9,
  "article_id": "11111111-1111-4111-8111-111111111111"
}
```

`event_type` 取值：`lookup_miss`、`lookup_hit`、`review_pass`、`review_fail`、`transfer_correct`、`transfer_wrong`、`manual_override`。`manual_override` 必须提供 `value`（目标掌握度）。

响应：

```json
{
  "word_sense_id": 2,
  "mastery": 0.92,
  "level": 2,
  "level_label": "轻量标记",
  "state": "reviewing",
  "changed": true,
  "reason": "transfer_correct 使掌握度 0.77 → 0.92；辅助等级由 L1 变为 L2（轻量标记，辅助降低）"
}
```

`confidence` 低于 `0.5` 时只记录事件、不改变掌握度，`changed` 为 `false`，`reason` 说明原因。

### `GET /mastery/{word_sense_id}`

返回该义项当前状态；从未产生事件的义项返回掌握度 `0`、等级 `0`、状态 `new`。

## 段落级词义标记

### `GET /articles/{article_id}/marks`

返回文章内每个已知词义在段落中的位置与当前辅助等级，供阅读器就地渲染退潮效果。这里的 `article_id` 是阅读模块的整数主键。

```json
{
  "article_id": "754a5cd5-7e82-4e6c-b499-d4f21e363b4d",
  "marks": [
    {
      "word_sense_id": 12,
      "sense_key": "address#v#deal_with",
      "lemma": "address",
      "surface": "address",
      "paragraph_index": 0,
      "start": 12,
      "end": 19,
      "level": 1,
      "level_label": "简短提示",
      "hint": "处理；应对",
      "kept": true
    }
  ],
  "level_counts": { "0": 3, "1": 1, "2": 0, "3": 0 }
}
```

`start` 与 `end` 相对段落文本，可直接用于切片。

标记不是复述标注结果，而是**在正文中扫描学习者已接触过的词形**。理由有两个：词典认识一篇文章里的每个词，全部标出来会把页面涂满；而查词时被判为歧义的词不会留下出现位置，收进生词本后就无处可标。按词形扫描后，一个词进入生词本，它在全文的每一处都会带上标记。

因此标记只覆盖已有掌握度记录的义项——收过的、复习过的、手动调整过的。同一词形有多个义项时取辅助等级最低的那个决定显示。

`hint` 只在等级不高于 `1` 时返回；`kept` 表示该义项是否已有复习卡片。标记按段落与起点排序，阅读器应一次取全，不要逐段请求。

## 阅读潮汐图

### `POST /articles/{article_id}/paragraph-events`

上报一个段落级行为。事件写入后不返回聚合结果，避免打断阅读。

```json
{
  "paragraph_index": 2,
  "event_type": "paragraph_exit",
  "dwell_seconds": 96.0
}
```

`event_type` 取值：`paragraph_enter`、`paragraph_exit`、`lookup`、`explain_request`、`repeat_read`。`paragraph_exit` 必须携带 `dwell_seconds`；`lookup` 可携带 `word_sense_id`，用于统计该段落被查的义项。

段落以序号标识：本模块不读取文章表，因此不校验序号是否超出文章长度，读取方应只上报真实存在的段落。

响应 `201`，返回已存储事件。

### `GET /articles/{article_id}/tide-map`

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "paragraphs": [
    {
      "paragraph_index": 2,
      "lookups": 3,
      "explain_requests": 1,
      "repeat_reads": 2,
      "dwell_seconds": 96.0,
      "excluded_dwells": 1,
      "difficulty_signal": 0.62,
      "evidence": { "lookup": 0.75, "explain": 0.5, "repeat": 1.0, "dwell": 0.4 },
      "top_senses": [
        { "word_sense_id": 2, "lemma": "address", "sense_key": "address#v#deal_with", "count": 2 }
      ]
    }
  ],
  "excluded_dwells": 1,
  "note": "停留低于 2 秒或高于 300 秒的段落已从时长中排除；困难度仅为行为代理值，不表示理解成绩。"
}
```

段落按 `difficulty_signal` 降序排列。`difficulty_signal` 是行为代理值，不是理解成绩。

## 本机档案

档案是本机数据分区，不是登录凭据。全新安装的 `users` 表为空，此时只有下表两个接口可用；其余接口需要先建立档案，并在请求头带上 `X-Yuelane-User`。

### `GET /users`

返回档案列表。空库返回 `[]`，不会隐式建档。

### `POST /users/first`

首次安装专用的一次性建档接口，无需请求头：

```json
{
  "name": "小林",
  "survey": { "goal": "读懂专业资料", "level_index": "2", "focus": "词汇记不牢" },
  "feeds": [{ "url": "https://news.mit.edu/rss/topic/research", "source": "MIT News" }]
}
```

调查答案存入该档案的 `settings.survey`。引导根据 `goal` 推荐来源，并根据 `level_index` 从本地词典选择词条，通过 `POST /users/me/baseline` 初始化 TideFade。`feeds` 保存引导中选定的订阅源。本机已有档案时，创建首个档案的接口返回 `409 already_bootstrapped`。

后续本机档案用 `POST /users` 创建。切换到从未完成调查的档案时，应用进入引导。完成或跳过问题后用 `PATCH /users/me` 持久化 `survey` 与显式的 `onboarded: true`。单独保存订阅源或 AI 配置不会完成调查。历史档案只有旧完成时间、未保存调查记录时，需要补做一次调查。托管账户不使用本机档案引导。

### `GET /users/presets`

返回项目预置的订阅源，供引导与用户页共用。

### `GET|PATCH /users/me`

返回或更新当前档案的设置（`level_baseline`、`feeds`、`ai`）。`POST /users/me/baseline` 把自测结果写成真实的掌握度等级，用于初始化 TideFade。

## 语境重逢

### `POST /echo/sentences`

向检索索引批量写入句子。由阅读模块在文章入库或更新后调用。

```json
{
  "items": [
    {
      "article_id": "11111111-1111-4111-8111-111111111111",
      "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
      "text": "We must address the problem.",
      "difficulty_score": 58.0
    }
  ]
}
```

响应 `{ "indexed": 1 }`。同一 `(article_id, sentence_id)` 重复提交时替换原条目，不会产生重复。

### `GET /echo/candidates`

为某个到期义项寻找陌生语境。

查询参数：`word_sense_id`（必填）、`limit`（默认 5）、`target_difficulty`（默认 50）。

```json
{
  "word_sense_id": 2,
  "candidates": [
    {
      "sentence_ref": 7,
      "article_id": "33333333-3333-4333-8333-333333333333",
      "sentence_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaa10",
      "text": "The mayor promised to address the housing crisis.",
      "difficulty_score": 61.0,
      "confidence": 0.85,
      "score": 0.736,
      "reason": "该句仍判定为同一词义（置信度 0.85），难度 61 与目标 50 的差距已计入排序"
    }
  ]
}
```

只返回**重新判定后仍属同一词义**的句子，且排除该用户已经看过的句子。无候选时返回空列表，不报错。

### `GET /echo/candidates/batch`

一次为多个到期义项取候选。`word_sense_ids` 以重复查询参数传入，最多 50 个：

```text
/echo/candidates/batch?word_sense_ids=2&word_sense_ids=5&limit=3
```

```json
{
  "items": [
    { "word_sense_id": 2, "candidates": [] },
    { "word_sense_id": 5, "candidates": [] }
  ],
  "requested": 2,
  "covered": 0,
  "missing": [],
  "note": "只统计仍能提供陌生语境的义项；覆盖不足说明语料尚未收录该词义的新句子。"
}
```

`missing` 列出不存在的义项 ID；其余合法义项即使没有候选也会返回条目，不会因一个脏 ID 丢弃整批结果。`covered` 只统计仍有候选的合法义项。

### `POST /echo/attempts`

提交一次语境验证的结果，同时更新掌握度。

```json
{ "word_sense_id": 2, "sentence_ref": 7, "correct": true }
```

```json
{
  "word_sense_id": 2,
  "correct": true,
  "mastery": 0.15,
  "level": 0,
  "level_label": "完整释义",
  "state": "learning",
  "reason": "transfer_correct 使掌握度 0.00 → 0.15；接近 L1 门槛，需连续 2 次达标（当前 1 次）"
}
```

正向结果为 `transfer_correct`，负向为 `transfer_wrong`，二者都经过 TideFade 状态机。

## 生词本

生词本收录的是学习者主动保留的义项。阅读时看到词只会记录出现位置；只有收词才创建复习卡片，也只有卡片会出现在生词本里。移出生词本会删除卡片，但保留掌握度历史。

### `GET /vocabulary`

查询参数：`scope` 取 `all`、`learning`、`mastered`、`due`；`q` 匹配词形、释义、原文语境与来源标题；`source` 按来源标题精确筛选，与分页、总数统计一致；`sort` 取 `recent` 或 `alphabetical`；`limit` 取 1–60；`offset` 用于分页。

```json
{
  "items": [
    {
      "word_sense_id": 12,
      "card_id": 4,
      "term": "address",
      "phonetic": null,
      "pos": "v",
      "definition": "处理；应对",
      "definition_en": "to deal with a problem or issue",
      "context": "She had to address the problem before sunrise.",
      "source": "What the Tide Leaves Behind",
      "article_ref": 1,
      "level": 0,
      "level_label": "完整释义",
      "mastery": 0.1,
      "state": "new",
      "due": true,
      "due_at": "2026-12-01T16:30:43Z",
      "added_at": "2026-12-01T16:30:43Z",
      "review_count": 0,
      "lapse_count": 0
    }
  ],
  "total": 1,
  "counts": { "all": 30, "learning": 24, "mastered": 6, "due": 3 },
  "sources": ["What the Tide Leaves Behind"]
}
```

`counts` 是整本生词本的全量计数，不受 `scope` 与 `q` 影响；`total` 是当前筛选的命中数。`article_ref` 是阅读模块的整数主键，仅用于跳回原文。

### `POST /vocabulary`

用三种标识之一指定义项，其余字段用于保留出处：

```json
{
  "sense_key": "address#v#deal_with",
  "article_id": "754a5cd5-7e82-4e6c-b499-d4f21e363b4d",
  "article_ref": 1,
  "source_title": "What the Tide Leaves Behind",
  "context": "She had to address the problem before sunrise."
}
```

- `word_sense_id`：数据库中已有的义项。
- `sense_key`：词典条目，服务端按需入库。
- `term` 与 `definition`：本地词典没有收录该词时，由学习者自己写释义。同一词形与同一释义复用同一条 `user` 义项。

重复提交同一义项返回同一张卡片，不产生重复记录。

### `DELETE /vocabulary/{word_sense_id}`

返回 `{"removed": true}`。卡片不存在时返回 `{"removed": false}`。

## 复习

### `GET /review/queue`

返回当前到期的卡片，最早到期在前。每张卡片带有四档评分各自会得到的间隔，供按钮直接显示。

```json
{
  "items": [
    {
      "card_id": 4,
      "word_sense_id": 12,
      "term": "address",
      "phonetic": null,
      "pos": "v",
      "definition": "处理；应对",
      "definition_en": "to deal with a problem or issue",
      "context": "She had to address the problem before sunrise.",
      "source": "What the Tide Leaves Behind",
      "state": "new",
      "due_at": "2026-12-01T16:30:43Z",
      "stability": 0.0,
      "difficulty": 0.0,
      "review_count": 0,
      "lapse_count": 0,
      "intervals": ["10 分钟", "15 分钟", "3 天", "16 天"]
    }
  ],
  "due_total": 1,
  "total_cards": 3
}
```

`intervals` 的顺序对应评分 1–4（忘记、困难、记得、简单）。

### `POST /review/{card_id}/grade`

```json
{ "rating": 3 }
```

`rating` 取 1–4。响应包含新的到期时间、间隔、调度理由，以及这次评分对辅助等级的影响：

```json
{
  "card_id": 4,
  "word_sense_id": 12,
  "rating": 3,
  "interval_days": 3.0,
  "due_at": "2026-12-04T16:30:43Z",
  "state": "review",
  "reason": "新词首次评分为记得，稳定性 3.17 天，3 天后复习",
  "mastery": 0.1,
  "level": 0,
  "level_label": "完整释义",
  "level_changed": false,
  "level_reason": "review_pass 使掌握度 0.00 → 0.10；辅助等级保持 L0"
}
```

评分同时推进 FSRS 排期与 TideFade 掌握度，两者在同一事务内完成。

### `GET /review/forecast`

查询参数 `days` 取 1–90。返回从今天起每天到期的卡片数，以及当前到期总数。

```json
{ "days": [1, 0, 0, 1, 0], "due_today": 1 }
```

## 学习报告

### `POST /insights/reading-time`

阅读器按小块上报前台阅读时间。返回 204。

```json
{ "article_ref": 1, "article_id": "754a5cd5-...", "day": "2026-12-02", "seconds": 120 }
```

`day` 是学习者本地日期，由客户端提供。同一文章同一天的记录累加，单日封顶八小时。

### `GET /insights/report`

查询参数 `today` 与 `offset_minutes` 可选；缺省时使用服务器本地时区。

```json
{
  "days": [{ "date": "2026-12-02", "minutes": 7, "reviewed": 1, "retained": 1, "words": 2, "article_ids": [1] }],
  "articles": [{ "id": 1, "title": "What the Tide Leaves Behind", "source": "阅澜测试读本", "progress": 50, "date": "2026-12-02" }],
  "skills": [{ "label": "记忆保持", "score": 100, "hint": "近 30 天 1 次复习中记得 1 次", "has_sample": true }],
  "forecast": [1, 0, 0, 1, 0],
  "total_cards": 3,
  "due_today": 1
}
```

`days` 固定返回 182 天，最后一天是 `today`。`skills` 的四条轴分别是词汇广度、记忆保持、阅读投入与语境完整。每项通过 `hint` 说明计算依据，通过 `has_sample` 标识是否有可供评分的样本。无样本时，`has_sample` 为 `false`，`score` 为 0。

## 错误码

| 错误码 | HTTP | 含义 |
| --- | --- | --- |
| `word_sense_not_found` | 404 | 义项不存在 |
| `sense_key_unknown` | 422 | `sense_key` 不在本地词典中 |
| `occurrence_range_invalid` | 422 | `end_offset` 小于 `start_offset` |
| `event_type_unknown` | 422 | 未知的掌握度事件类型 |
| `manual_value_required` | 422 | `manual_override` 缺少目标掌握度 |
| `paragraph_event_unknown` | 422 | 未知的段落事件类型 |
| `dwell_missing` | 422 | `paragraph_exit` 缺少 `dwell_seconds` |
| `word_sense_ids_missing` | 422 | 批量检索未提供义项 |
| `word_sense_ids_too_many` | 422 | 批量检索超过 50 个义项 |
| `scope_unknown` | 422 | 未知的生词本筛选条件 |
| `sort_unknown` | 422 | 未知的生词本排序方式 |
| `review_card_not_found` | 404 | 复习卡片不存在 |
| `notebook_inconsistent` | 500 | 收词后未能读回生词条目 |

## 个人数据导出

`GET /api/v1/backups/personal` 下载当前档案的 JSON 数据。托管模式从登录会话确定身份，忽略客户端指定的档案；响应禁止缓存，不包含登录凭据或 AI 设置。数据用于查阅，不提供导入恢复。

## 词典配置

- 完整 ECDICT 词库文件需要本地导入；内置高频词典随仓库分发：
  `python scripts/import_ecdict.py <stardict.csv> --target data/ecdict.db`，
  并通过 `YUELANE_ECDICT_PATH` 配置。

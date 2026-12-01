# 功能 API

本文覆盖学习实验室（SyntaxLab、MirrorRead、Perspective、Independence Index）与差异化功能模块（TideFade、TideMap、LexiDNA、ContextEcho）的接口。文章导入、阅读器、生词本、复习与难度标注由基础功能模块提供，接口不在本文定义。当前接口服务 Local Edition，客户端不传用户 ID。

版本：`v0.1`
基础路径：`/api/v1`

## 通用约定

- 请求与响应为 `application/json`，字段使用 `snake_case`。
- 时间使用 ISO 8601 UTC 字符串，例如 `2026-12-01T12:00:00Z`。
- 失败响应沿用 FastAPI 的 `detail` 结构，并携带稳定错误码：

```json
{ "detail": { "code": "word_sense_not_found", "message": "词义不存在" } }
```

- 本地版为单用户形态，服务端使用预置本地用户承载私有数据，客户端不传 `user_id`。

## 与基础功能模块的边界

| 数据 | 归属 |
| --- | --- |
| 文章、段落、句子 | 阅读模块 |
| 词义、义项出现位置、掌握度、辅助等级 | 差异化模块 |
| 阅读器渲染与划词交互 | 前端 |

`WordOccurrence` 只保存 `article_id` 与 `sentence_id` UUID，不声明外键，本模块不创建或删除文章。阅读模块删除文章后，本模块的义项记录仍然保留，因为掌握度属于用户而不属于文章。

`sense-marks` 只返回**已记录**的义项出现位置。阅读器打开文章时应先调用 `resolve`（用户划词时）或由阅读模块批量提交已判定的义项，再由本接口取回标记。

## 学习实验室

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
- `provider`、`analysis_mode`、`confidence`：分析来源与置信度。

本地分析模式为启发式，不等同于完整依存句法模型。配置 AI Provider 时，可将忠实中文翻译补充到 `translation`，结构结果仍由本地算法产生。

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

`generated` 始终为 `true`，表示简化文本属于生成内容。无 AI 配置时，`provider` 为 `local-rule-based`；AI 输出校验失败时，响应保留 `warning` 并使用本地结果。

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

## 阅读潮汐图

### `POST /articles/{article_id}/paragraph-events`

上报一个段落级行为。事件写入后不返回聚合结果，避免打断阅读。

```json
{
  "paragraph_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb12",
  "event_type": "paragraph_exit",
  "dwell_seconds": 96.0
}
```

`event_type` 取值：`paragraph_enter`、`paragraph_exit`、`lookup`、`explain_request`、`repeat_read`。`paragraph_exit` 必须携带 `dwell_seconds`；`lookup` 可携带 `word_sense_id`，用于统计该段落被查的义项。

响应 `201`，返回已存储事件。

### `GET /articles/{article_id}/tide-map`

```json
{
  "article_id": "11111111-1111-4111-8111-111111111111",
  "paragraphs": [
    {
      "paragraph_id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbb12",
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

## 尚未实现

- AI 语境释义；本模块的词义判定完全基于本地词典，不依赖在线模型。
- ECDICT 词库文件需要本地导入，不随版本控制分发：
  `python scripts/import_ecdict.py <stardict.csv> --target data/ecdict.db`，
  并通过 `YUELANE_ECDICT_PATH` 配置。
- 兴趣匹配：`echo/candidates` 目前只接受 `target_difficulty`，用户画像与主题偏好尚未接入。

# API 契约｜差异化功能

本文只覆盖差异化功能模块（LexiDNA、TideFade）的接口。文章导入、阅读器、生词本、复习与难度标注由基础功能模块提供，接口不在本文定义。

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

`WordOccurrence` 只保存 `article_id` 与 `sentence_id` 整数，不声明外键，本模块不创建或删除文章。阅读模块删除文章后，本模块的义项记录仍然保留，因为掌握度属于用户而不属于文章。

`sense-marks` 只返回**已记录**的义项出现位置。阅读器打开文章时应先调用 `resolve`（用户划词时）或由阅读模块批量提交已判定的义项，再由本接口取回标记。

## 词义判定

### `POST /lexicon/resolve`

判定一个词形在给定句子中使用的是哪个义项。

请求：

```json
{
  "sentence": "The report must address the problem of noise.",
  "surface": "address",
  "article_id": 1,
  "sentence_id": 48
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

列出本地词典当前提供的全部义项，用于调试与演示。

## 义项出现位置

### `POST /lexicon/occurrences`

记录「某个句子使用了某个义项」。相同句子、相同起始位置、相同义项重复提交时返回已有记录。

请求：

```json
{
  "sense_key": "address#v#deal_with",
  "article_id": 1,
  "sentence_id": 48,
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
  "article_id": 1,
  "sentence_id": 48,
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
  "article_id": 1,
  "marks": [
    {
      "occurrence_id": 7,
      "word_sense_id": 2,
      "sense_key": "address#v#deal_with",
      "lemma": "address",
      "surface": "address",
      "sentence_id": 48,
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
  "article_id": 1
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

## 错误码

| 错误码 | HTTP | 含义 |
| --- | --- | --- |
| `word_sense_not_found` | 404 | 义项不存在 |
| `sense_key_unknown` | 422 | `sense_key` 不在本地词典中 |
| `occurrence_range_invalid` | 422 | `end_offset` 小于 `start_offset` |
| `event_type_unknown` | 422 | 未知的掌握度事件类型 |

## 尚未实现

- TideMap（段落级困难分布）与 ContextEcho（语境重逢）的接口。
- 义项判定结果的批量提交接口；当前需要逐条调用 `occurrences`。
- AI 语境释义；本模块的判定完全基于本地词典，不依赖在线模型。

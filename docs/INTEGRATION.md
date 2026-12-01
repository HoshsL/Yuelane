# 差异化模块对接说明

适用范围：TideFade（退潮）、TideMap（阅读潮汐图）、LexiDNA（词义指纹）、ContextEcho（语境重逢）四项功能与阅读模块、前端之间的接口约定。

阅读者：负责文章与阅读器的基础功能开发者、负责页面的前端开发者。

## 1. 模块边界

| 数据 | 归属 | 说明 |
| --- | --- | --- |
| 文章、段落、句子 | 阅读模块 | 存储与生命周期完全由阅读模块负责 |
| 词义、义项出现位置 | 差异化模块 | `lexemes`、`word_senses`、`word_occurrences` |
| 掌握度与辅助等级 | 差异化模块 | `user_sense_mastery`、`assistance_records`、`sense_event_log` |
| 段落级阅读行为 | 差异化模块 | `paragraph_events`，只用于 TideMap |
| 语境索引 | 差异化模块 | `echo_sentences`、`echo_lemmas`、`echo_seen` |

差异化模块**不创建、不删除、不修改文章**。`word_occurrences` 与 `paragraph_events` 中的 `article_id`、`sentence_id`、`paragraph_id` 只是整数引用，没有外键约束。

因此：阅读模块删除文章后，词义掌握记录与语境索引不会被级联删除。掌握度属于用户，不属于文章；这是刻意设计，不是遗漏。

## 2. 需要确认的三件事

以下三点未确认前，联调会出现类型或时序错误。

1. **主键类型**。`article_id`、`sentence_id`、`paragraph_id` 当前按整数存储。若阅读模块使用 UUID 或复合主键，本模块需要改列类型并新增迁移。这是唯一的硬阻塞。
2. **索引与标注的触发方**。建议由阅读模块在文章入库后调用 `POST /echo/sentences`，在打开文章前调用 `POST /lexicon/annotate`（`persist=true`）。若改由前端触发，需要确认它拿到的是整篇正文还是逐句文本。
3. **划词流程**。当前约定为：前端划词 → `POST /lexicon/resolve` → 用户在候选中确认 → `POST /lexicon/occurrences`。若希望减少一次往返，可改用 `annotate` 的返回结果直接渲染，由用户在歧义项上确认后再提交。

## 3. 调用时序

```text
文章入库
  └─ POST /echo/sentences                批量推入句子，建立倒排索引

打开文章
  ├─ POST /lexicon/annotate              persist=true，一次标注全文句子
  └─ GET  /articles/{id}/sense-marks     一次取回全部标记，用于渲染

阅读过程中
  └─ POST /articles/{id}/paragraph-events
        paragraph_enter / paragraph_exit（带 dwell_seconds）
        lookup（带 word_sense_id）/ explain_request / repeat_read

阅读结束
  └─ GET  /articles/{id}/tide-map        困难段落与建议复习义项

复习
  ├─ GET  /echo/candidates/batch         按到期义项批量取陌生语境
  └─ POST /echo/attempts                 作答结果回写掌握度与辅助等级
```

`sense-marks` 必须一次取全，不要逐词请求：阅读页每划一次词打一次后端会把阅读体验打碎。

## 4. 接口清单

| 功能 | 方法 | 路径 | 调用方 | 时机 |
| --- | --- | --- | --- | --- |
| LexiDNA | POST | `/lexicon/resolve` | 前端 | 用户划词 |
| LexiDNA | POST | `/lexicon/annotate` | 阅读模块或前端 | 打开文章 |
| LexiDNA | POST | `/lexicon/occurrences` | 前端 | 用户确认词义后 |
| LexiDNA | GET | `/lexicon/senses/{sense_id}` | 前端 | 展示词义详情 |
| LexiDNA | GET | `/lexicon/entries` | 调试 | 查看本地词典 |
| TideFade | GET | `/articles/{article_id}/sense-marks` | 前端 | 打开文章 |
| TideFade | POST | `/mastery/events` | 前端 | 查词、复习、手动调整 |
| TideFade | GET | `/mastery/{word_sense_id}` | 前端 | 查看单个义项状态 |
| TideMap | POST | `/articles/{article_id}/paragraph-events` | 前端 | 阅读过程中 |
| TideMap | GET | `/articles/{article_id}/tide-map` | 前端 | 阅读结束 |
| ContextEcho | POST | `/echo/sentences` | 阅读模块 | 文章入库后 |
| ContextEcho | GET | `/echo/candidates` | 前端 | 复习单个义项 |
| ContextEcho | GET | `/echo/candidates/batch` | 前端 | 复习多个到期义项 |
| ContextEcho | POST | `/echo/attempts` | 前端 | 用户作答后 |

字段细节见 [API 契约](./API.md)，判定逻辑见 [差异化功能算法](./ALGORITHM.md)。

## 5. 数据契约

### 偏移量坐标系

`word_occurrences` 与 `sense-marks` 中的 `start_offset`、`end_offset` 相对**句子文本**，与句子自身的字符区间一致。`annotate` 返回的偏移同样是句子内偏移。

本模块不处理文章级或段落级偏移；阅读模块若需要跨句高亮，需要自行按段落拼接。

### 事件类型与必填字段

| 事件 | 必填 | 建议 |
| --- | --- | --- |
| `paragraph_enter` | `paragraph_id` | — |
| `paragraph_exit` | `paragraph_id`、`dwell_seconds` | 缺少 `dwell_seconds` 返回 422 |
| `lookup` | `paragraph_id` | 带 `word_sense_id`，否则 TideMap 无法给出建议复习义项 |
| `explain_request` | `paragraph_id` | — |
| `repeat_read` | `paragraph_id` | — |

`dwell_seconds` 小于 2 秒或大于 300 秒时不会被计入停留，但仍会记录事件并在响应中以 `excluded_dwells` 报告。

### `confidence` 的语义

`confidence` 为 0 表示**没有证据**，不表示判定错误。它低于 0.5 时，TideFade 只记录事件、不改变掌握度。前端不要把 0 当成「答错了」，也不要据此扣分。

### 幂等

- `POST /lexicon/occurrences`：同一句子、同一起始位置、同一义项重复提交返回已有记录。
- `POST /lexicon/annotate`：`persist=true` 可重复调用，不会产生重复记录。
- `POST /echo/sentences`：同一 `(article_id, sentence_id)` 重复提交时替换原条目。
- `POST /echo/attempts`：同一句子的重复作答都会更新掌握度，但该句不会再次出现在候选中。

## 6. 错误码

| 错误码 | HTTP | 含义 |
| --- | --- | --- |
| `word_sense_not_found` | 404 | 义项不存在 |
| `sense_key_unknown` | 422 | `sense_key` 不在本地词典中 |
| `occurrence_range_invalid` | 422 | `end_offset` 小于 `start_offset` |
| `event_type_unknown` | 422 | 未知的掌握度事件类型 |
| `paragraph_event_unknown` | 422 | 未知的段落事件类型 |
| `dwell_missing` | 422 | `paragraph_exit` 缺少 `dwell_seconds` |
| `word_sense_ids_missing` | 422 | 批量检索未提供义项 |
| `word_sense_ids_too_many` | 422 | 批量检索超过 50 个义项 |

失败响应统一为 `{ "detail": { "code": "...", "message": "..." } }`。

## 7. 联调验收清单

- [ ] 空库执行 `python -m alembic -c backend/alembic.ini upgrade head`，创建 10 张业务表
- [ ] 文章入库后调用 `POST /echo/sentences`，返回的 `indexed` 与提交句数一致
- [ ] 调用 `POST /lexicon/annotate`（`persist=true`）后，`sense-marks` 能返回标记
- [ ] 词义判定为歧义时，`sense_key` 为 `null`，且不产生 `sense-marks` 记录
- [ ] 以 `confidence` 0.3 提交 `POST /mastery/events`，掌握度不变
- [ ] 上报 `paragraph_exit` 且 `dwell_seconds` 为 900，`tide-map` 中该段 `excluded_dwells` 加一
- [ ] 删除文章后，`GET /mastery/{word_sense_id}` 仍返回原有掌握度
- [ ] 同一句子作答后，再次 `GET /echo/candidates` 不再返回该句

可执行版本：`python scripts/demo_differentiation.py` 用内存数据库跑完整动线，不触碰本地数据库。

## 8. 已知限制

- 本地词典为 16 条手工义项，覆盖范围有限。ECDICT 的授权确认后通过替换 `DictionaryProvider` 接入，接口与数据模型不变。
- TideMap 的切屏判断依赖停留时长上限的推断，不是 `Page Visibility API` 的真实事件。前端若能上报可见性，应改为显式标记。
- 没有时间衰减：长期不复习的词掌握度不会自然下降，待接入 FSRS 复习记录后补充。
- 本地版为单用户形态，服务端使用预置本地用户；认证与多用户隔离属于 Phase 3，本模块未定义相关接口。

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

差异化模块**不创建、不删除、不修改文章**。`word_occurrences` 中的 `article_id`、`sentence_id` 是 UUID 引用，没有外键约束；`paragraph_events` 以段号引用段落，段落本身没有独立表。

因此：阅读模块删除文章后，词义掌握记录与语境索引不会被级联删除。掌握度属于用户，不属于文章；这是刻意设计，不是遗漏。

## 2. 已确认的三项对接决策

1. **主键类型**：`article_id`、`sentence_id` 使用 UUID；`paragraph_events` 以段号（`paragraph_index`）标识段落，因为阅读器按位置寻址，段落也没有独立表。API、ORM 和迁移保持一致。
2. **索引与标注的触发方**：由阅读模块在服务端调用 `app.services.reading_integration.index_article_sentences` 和 `annotate_article_sentences`。前端只读取 `/articles/{id}/marks` 与语境候选，不负责建立索引或批量标注。该接口由阅读模块按词形扫描学习者已接触的义项生成，不依赖标注结果。
3. **词典来源**：`CompositeDictionary` 依序询问三个 Provider——手写种子义项、仓库内置的高频词表（`backend/app/resources/dictionary.csv.gz`）、可选的完整 ECDICT（`YUELANE_ECDICT_PATH`）。前两层保证克隆后立即可用，第三层把覆盖扩到约 77 万词条。

## 3. 调用时序

```text
文章入库
  └─ reading_integration.index_article_sentences()   建立倒排索引

打开文章
  ├─ reading_integration.index_article_sentences()    首次打开时补齐索引（旧数据）
  ├─ reading_integration.annotate_article_sentences() 一次标注并持久化全文句子
  └─ GET  /articles/{id}/marks    一次取回全部标记，用于渲染

阅读过程中
  └─ POST /articles/{article_id}/paragraph-events
        paragraph_enter / paragraph_exit（带 dwell_seconds）
        lookup（带 word_sense_id）/ explain_request / repeat_read

阅读结束
  └─ GET  /articles/{article_id}/tide-map        困难段落与建议复习义项

复习
  ├─ GET  /echo/candidates/batch         按到期义项批量取陌生语境
  └─ POST /echo/attempts                 作答结果回写掌握度与辅助等级
```

标记必须一次取全，不要逐词请求：阅读页每划一次词打一次后端会把阅读体验打碎。

## 4. 接口清单

| 功能 | 方法 | 路径 | 调用方 | 时机 |
| --- | --- | --- | --- | --- |
| LexiDNA | POST | `/lexicon/resolve` | 前端 | 用户划词 |
| LexiDNA | 内部服务 | `annotate_article_sentences()` | 阅读模块 | 打开文章 |
| LexiDNA | POST | `/lexicon/occurrences` | 前端 | 用户确认词义后 |
| LexiDNA | GET | `/lexicon/senses/{sense_id}` | 前端 | 展示词义详情 |
| LexiDNA | GET | `/lexicon/entries` | 调试 | 查看本地词典 |
| TideFade | GET | `/articles/{article_id}/sense-marks` | 调试与原始视图 | 打开文章 |
| TideFade | GET | `/articles/{id}/marks` | 前端 | 打开文章，按词形扫描学习者词汇 |
| TideFade | POST | `/mastery/events` | 前端 | 查词、复习、手动调整 |
| TideFade | GET | `/mastery/{word_sense_id}` | 前端 | 查看单个义项状态 |
| TideMap | POST | `/articles/{article_id}/paragraph-events` | 前端 | 阅读过程中 |
| TideMap | GET | `/articles/{article_id}/tide-map` | 前端 | 阅读结束 |
| ContextEcho | 内部服务 | `index_article_sentences()` | 阅读模块 | 文章入库后 |
| ContextEcho | GET | `/echo/candidates` | 前端 | 复习单个义项 |
| ContextEcho | GET | `/echo/candidates/batch` | 前端 | 复习多个到期义项 |
| ContextEcho | POST | `/echo/attempts` | 前端 | 用户作答后 |

字段细节见 [API 契约](./API.md)，判定逻辑见 [差异化功能算法](./ALGORITHM.md)。

## 5. 数据契约

### 偏移量坐标系

`word_occurrences` 与 `sense-marks` 中的 `start_offset`、`end_offset` 相对**句子文本**，与句子自身的字符区间一致。`annotate` 返回的偏移同样是句子内偏移。

本模块不处理文章级或段落级偏移；阅读模块若需要跨句高亮，需要自行按段落拼接。

### 标识映射

阅读模块的文章用整数主键存储，对差异化模块只暴露 UUID：

| 标识 | 来源 | 说明 |
| --- | --- | --- |
| `article_id`（UUID） | `Article.uid` | 每篇文章一个，建行时生成，删除后不复用 |
| `sentence_id`（UUID） | `services/articles.py` 的 `reading_sentences()` | `uuid5(命名空间, "<article uid>:<段落序号>:<句序号>")` |
| `paragraph_index` | 段落序号，从 0 开始 | 与句子 id 中的段号一致 |

句子 id 由文本位置派生，同一段落同一位置的句子永远得到同一个 id，因此重复索引或重复标注都是幂等的。文章正文被改写时应视为新内容：改写会改变句序与文本，旧句子留在索引里不会再被引用，但掌握度记录不受影响。

`/articles/{article_id}/sense-marks`、`/articles/{article_id}/paragraph-events`、`/articles/{article_id}/tide-map` 里的 `article_id` 是这个 UUID，不是 `GET /articles/{id}` 的整数 id。阅读模块在 `GET /articles/{id}` 的详情响应里返回 `uid`，前端用它调用上述接口。

调用时机：文章入库（`POST /articles`、外刊刷新）时建立句子索引；打开文章时，若该文章还没有词义标记，则补一次索引与标注。两处都由服务端触发，前端不参与。

### 事件类型与必填字段

| 事件 | 必填 | 建议 |
| --- | --- | --- |
| `paragraph_enter` | `paragraph_index` | — |
| `paragraph_exit` | `paragraph_index`、`dwell_seconds` | 缺少 `dwell_seconds` 返回 422 |
| `lookup` | `paragraph_index` | 带 `word_sense_id`，否则 TideMap 无法给出建议复习义项 |
| `explain_request` | `paragraph_index` | — |
| `repeat_read` | `paragraph_index` | — |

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
| `manual_value_required` | 422 | `manual_override` 缺少目标掌握度 |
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

- 完整 ECDICT 由 `EcdictDictionary` 读取本地 SQLite，不随仓库分发。下载 `ecdict.csv` 后运行 `python scripts/import_ecdict.py ecdict.csv --target data/ecdict.db`，再设置 `YUELANE_ECDICT_PATH`。内置词典子集由 `scripts/build_bundled_dictionary.py` 从同一份 CSV 生成，遵守上游 MIT 许可。
- ECDICT 的英文释义被用作区分线索，属于近似匹配；当一个词有多个义项且上下文没有足够线索时仍返回歧义，不自动猜测。
- TideMap 的切屏判断依赖停留时长上限的推断，不是 `Page Visibility API` 的真实事件。前端若能上报可见性，应改为显式标记。
- 没有时间衰减：长期不复习的词掌握度不会自然下降，待接入 FSRS 复习记录后补充。
- 本地版为单用户形态，服务端使用预置本地用户；认证与多用户隔离属于 Phase 3，本模块未定义相关接口。

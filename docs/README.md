# 项目文档索引

本目录是开发与评审的导航入口。先遵循仓库根目录的 [AGENTS.md](../AGENTS.md)，再按任务阅读下列资料；文档中的规划、示例和原型不代表相应业务功能已经实现。

## 按任务查找

| 任务 | 优先查阅 | 重点 |
| --- | --- | --- |
| 产品范围或阶段 | [产品概要](./PRODUCT_BRIEF.md)、[功能规划](./FEATURES.md)、[路线图](./ROADMAP.md)、[决策记录](./DECISIONS.md) | 区分已实现、规划中和待确认事项。 |
| 架构、数据或 API | [技术架构](./ARCHITECTURE.md)、[核心数据模型](./DATA_MODEL.md)、[功能 API](./API.md)、[学习与差异化功能算法](./ALGORITHM.md)、[差异化模块对接说明](./INTEGRATION.md) | 保持本地优先、模块边界和私有数据隔离；核对证据、降级与指数口径，以及阅读模块与差异化模块的对接约定。 |
| AI 参与项目协作 | [AI 辅助代码审查](./AI_COLLABORATION.md) | PR 首次及增量审查；了解接口配置、发送范围和人工复核要求。 |
| 页面布局、品牌或交互 | [设计语言](./design-language.md)的对应章节、[页面布局原型](../design-system/layouts.html) | 查看目标页面、断点、交互层级和设计红线。 |
| 色彩、字号、间距或其他 Token | [Token 规范](./design-tokens.md)、[tokens.css](../design-system/tokens.css) | 文档说明语义与用途；CSS 是当前实际生效的变量定义。 |
| 组件 | [组件设计系统](./design-system.md)的对应组件、[设计展示页](../design-system/index.html) | 查看状态、尺寸、键盘与无障碍要求；先确认组件是否已经实现。 |
| 动效、页面切换与转场 | [设计语言 §7 动效体系](./design-language.md#7-动效体系)、[展示页动效区](../design-system/index.html#motion) | 时长与曲线 token、页面切换矩阵、组件切换节奏；对照验收清单 G 组。 |
| 设计检查 | [设计验收清单](./design-review-checklist.md) | 只核对本次交付适用的条目，记录通过、未通过、未验证和不适用。 |
| 标志与 favicon | [标志规范](./design-language.md#21-标志概念开卷见澜)、[logo.svg](../design-system/logo.svg)、[favicon.svg](../design-system/favicon.svg) | 复用现有资产；最终商用授权状态见决策记录。 |

## 文档与实现的关系

- [设计语言](./design-language.md)规定产品的视觉原则、页面和交互；[Token 规范](./design-tokens.md)规定变量语义；[组件设计系统](./design-system.md)细化组件。验收时使用[设计验收清单](./design-review-checklist.md)中适用的条目。
- [tokens.css](../design-system/tokens.css)是现有 CSS 变量的实际取值，不代表每种组合都已通过无障碍验收。文档与实现不一致时，先记录两者和影响范围，按任务修复或报告；不要把任一方的存在当作已经通过验证。
- [设计展示页](../design-system/index.html)是组件示例及反面示例的展示文档；其侧栏是文档目录，不是产品导航。它包含模拟数据、演示交互和用于说明的直接色值。[布局原型](../design-system/layouts.html)是低保真示意，不是生产页面或组件实现。不要直接复制展示页的外壳、反面示例或模拟行为到产品。
- [DESIGN_SYSTEM.md](./DESIGN_SYSTEM.md)是早期视觉简要，用于保留背景；具体设计实施使用上述 v1 规范。它与小写连字符文件 `design-system.md` 是两个不同文件，注意大小写和命名。
- 当前 [frontend](../frontend/) 实现了文章库、基础阅读器、四个学习实验室和三个学习页界面。示例读本、生词、复习卡和学习统计只在本地开发和测试时通过内存 Mock 提供；生词本、复习和报告在真实学习数据接入前只提供导航与空态。`frontend/tailwind.config.cjs` 映射部分 Token，[Token 规范中的完整映射](./design-tokens.md#11-tailwind-主题映射)为参考。Lucide 提供操作图标。

## 已知问题与待确认事项

1. **对比度**：Neutral 标签的 `#68736D` 文字在 `#E9ECE7` 背景上约为 4.13:1，低于普通文字要求的 4.5:1。默认控件边界在雾色底上需加深。实际背景组合见[对比度表](./design-language.md#36-对比度实测表)。
2. **原型差异**：[发现页规范](./design-language.md#61-发现页-discovery)规定主推区为 6/6，而布局原型展示 7/5。阅读版心居中，原型中的偏移版心与批注栏调整属于提议。一级复习页沿用主导航，56px 顶栏用于进入复习会话后。
3. **待确认决策**：中文文章标题字体、v1 夜读入口及发现页「继续阅读」见[设计语言开放问题](./design-language.md#12-开放问题)；最终 Logo、字体及其他资产的授权状态见[决策记录](./DECISIONS.md)。不要把建议或现有演示资产当成已确认的授权或功能。
4. **分析组件 Token**：句子解析与原文证据标记已补入 Analysis 语义 / 组件 Token，并同步 CSS、Tailwind 映射和组件规范。学习趋势图实际使用 `--yl-chart-grid` 的 `#DDE3DC`；设计语言中旧描述仍记录为 `#E9ECE7`，后续修订设计语言时需去除这处文本冲突。
5. **主键口径不一**：差异化模块以 UUID 引用 `article_id`、`sentence_id`、`paragraph_id`，而阅读模块的文章与段落目前使用整数主键，且尚未调用 `app.services.reading_integration` 建立语境索引与词义标注。两套接口各自可用，打通需在阅读模块侧统一标识类型并发起调用，见[差异化模块对接说明](./INTEGRATION.md)。

## 执行与验证

1. 先确认任务范围和现有实现，阅读上表中相关章节；不要因原型包含某个功能而擅自实现它。
2. 复用语义 / 组件 Token 和现有品牌资产。需要新增或变更规范时，同步更新文档、CSS、实际使用到的配置及相关展示，并说明影响。
3. 按改动选择可执行检查。前端可运行 `npm --prefix frontend run build`；后端依赖安装后可运行 `python -m pytest backend/tests`。运行方式见[项目 README](../README.md)。
4. 涉及 UI 时，按适用项核对设计清单和 1440 / 1280 / 1024 / 768 / 375px 布局，以及键盘、对比度、缩放和减少动效。无法执行的检查如实标记；不要把构建成功等同于设计或无障碍验收通过。

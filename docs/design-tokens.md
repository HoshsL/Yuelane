# 阅澜 Yuelane · Design Tokens

> 本文规定 Token 的语义、设计值和使用方式；[`design-system/tokens.css`](../design-system/tokens.css) 是当前运行时变量定义。两者或无障碍要求存在差异时，记录并处理差异，不把任何一方的存在等同于验收通过。
> 版本 v1.0 · 单位说明：颜色 HEX / 尺寸 px。按任务查找与已知问题见[项目文档索引](./README.md)。

---

## 目录

1. [Token 分层与命名](#1-token-分层与命名)
2. [Color Tokens](#2-color-tokens)
3. [Typography Tokens](#3-typography-tokens)
4. [Spacing Tokens](#4-spacing-tokens)
5. [Radius Tokens](#5-radius-tokens)
6. [Border Tokens](#6-border-tokens)
7. [Shadow Tokens](#7-shadow-tokens)
8. [Motion Tokens](#8-motion-tokens)
9. [Layout & Breakpoint Tokens](#9-layout--breakpoint-tokens)
10. [shadcn/ui 桥接层](#10-shadcnui-桥接层)
11. [Tailwind 主题映射](#11-tailwind-主题映射)
12. [使用规则与校验](#12-使用规则与校验)

---

## 1. Token 分层与命名

```
Primitive  --yl-{hue}-{step}          #244F43 → --yl-sea-800
Semantic   --yl-{category}-{role}     --yl-text-primary
Component  --yl-{component}-{prop}    --yl-btn-height-md
```

**三层消费规则**

| 层 | 谁能用 | 示例 |
| --- | --- | --- |
| Primitive | 仅 Semantic 层内部引用 | `--yl-surface-inverse: var(--yl-sea-800)` |
| Semantic | 页面、业务组件 | `bg-surface-canvas` |
| Component | 对应组件内部 | `--yl-btn-height-md` |

**禁止**：页面代码出现十六进制色值；页面代码出现 `--yl-sea-*`；组件间互相覆盖 Component Token。

---

## 2. Color Tokens

### 2.1 Primitive · Sea（深海绿族）

品牌主色族，同时承担 success / info / 交互 三种语义。

| Token | HEX | 用途 |
| --- | --- | --- |
| `--yl-sea-50` | `#F3F7F3` | 极浅底、hover 背景 |
| `--yl-sea-100` | `#E6EDE7` | 选中底、成功背景、图表填充 |
| `--yl-sea-200` | `#CDDCD0` | 浅描边、热力格 1 |
| `--yl-sea-300` | `#B5C9BB` | Sea Glass：次级描边、已保存下划线 |
| `--yl-sea-400` | `#8AA795` | 图表次级、热力格 3 |
| `--yl-sea-500` | `#527966` | Sea Green：次要强调 |
| `--yl-sea-600` | `#42695A` | 进度条、图表主线 |
| `--yl-sea-700` | `#33584A` | 链接、ghost 按钮文字 |
| `--yl-sea-800` | `#244F43` | Deep Sea：主按钮、品牌色 |
| `--yl-sea-900` | `#1B3C33` | 主按钮 hover、深色区块 |
| `--yl-sea-950` | `#12261F` | 主按钮 active |

### 2.2 Primitive · Paper（中性纸色族）

| Token | HEX | 用途 |
| --- | --- | --- |
| `--yl-paper` | `#F7F6F1` | Paper：全局底色 |
| `--yl-white` | `#FFFFFF` | White：内容面 |
| `--yl-fog` | `#E9ECE7` | Fog：凹陷区、禁用底 |
| `--yl-mist` | `#DCE5DC` | Mist Green：选中底、徽章底 |
| `--yl-ink` | `#27332E` | Ink：正文与标题 |
| `--yl-ink-2` | `#68736D` | Secondary Text：次要文字 |
| `--yl-ink-2-strong` | `#5C6862` | 雾色底上的次级文字：标签等小字号场景 |
| `--yl-ink-3` | `#8B958E` | 仅禁用 / 装饰 |
| `--yl-border` | `#DDE3DC` | Border：装饰性分隔线 |
| `--yl-border-mid` | `#CBD4C9` | 中等描边（卡片 hover） |
| `--yl-border-ctl` | `#7E8C82` | 表单控件静态描边 |

### 2.3 Primitive · Sand（沙金族）

| Token | HEX | 用途 |
| --- | --- | --- |
| `--yl-sand-50` | `#FAF6EF` | 极浅警示底 |
| `--yl-sand-100` | `#F4EDE2` | 警示背景、难度徽章 |
| `--yl-sand-200` | `#EAE3D6` | Warm Sand：浅色区块 |
| `--yl-sand-300` | `#D9C6A8` | 装饰描边 |
| `--yl-sand-400` | `#CBAE85` | 图表辅助 |
| `--yl-sand-500` | `#C59A68` | Sand Gold：强调下划线、eyebrow |
| `--yl-sand-600` | `#A87F52` | 句子解析修饰标记 |
| `--yl-sand-700` | `#8A6236` | **唯一可用的沙金文字色** |
| `--yl-sand-800` | `#6C4C29` | 深底上的沙金文字 |

### 2.4 Primitive · Coral（珊瑚族）

| Token | HEX | 用途 |
| --- | --- | --- |
| `--yl-coral-50` | `#FAF1EE` | 危险按钮 hover 底 |
| `--yl-coral-100` | `#F3E3DE` | 错误提示背景 |
| `--yl-coral-200` | `#E7CBC4` | 危险描边 |
| `--yl-coral-300` | `#D6A79C` | 装饰 |
| `--yl-coral-500` | `#B96E60` | Muted Coral：错误图标、边框 |
| `--yl-coral-600` | `#A15A4C` | 危险按钮文字 |
| `--yl-coral-700` | `#8A4A3E` | 错误文字（可访问） |
| `--yl-coral-800` | `#6F3A31` | 深底错误文字 |

### 2.5 Semantic · Surface

| Token | 值 | 说明 |
| --- | --- | --- |
| `--yl-surface-canvas` | `#F7F6F1` | 页面底色 |
| `--yl-surface-raised` | `#FFFFFF` | 卡片、浮层 |
| `--yl-surface-sunken` | `#E9ECE7` | 输入区、凹陷分区 |
| `--yl-surface-muted` | `#DCE5DC` | 徽章底、次级按钮底 |
| `--yl-surface-subtle` | `#F3F7F3` | 极浅绿底（表格行 hover） |
| `--yl-surface-inverse` | `#244F43` | 深色区块、页脚 |
| `--yl-surface-inverse-2` | `#1B3C33` | 深色区块内层 |
| `--yl-surface-hover` | `rgba(36,79,67,0.045)` | 通用 hover |
| `--yl-surface-active` | `rgba(36,79,67,0.080)` | 通用 active |
| `--yl-surface-selected` | `#EDF3EE` | 选中行 |
| `--yl-surface-scrim` | `rgba(39,51,46,0.32)` | 遮罩 |
| `--yl-surface-scrim-deep` | `rgba(39,51,46,0.48)` | 强遮罩（媒体预览） |

### 2.6 Semantic · Text

| Token | 值 | 对比度（on Paper） | 说明 |
| --- | --- | --- | --- |
| `--yl-text-primary` | `#27332E` | 12.14:1 | 正文、标题 |
| `--yl-text-secondary` | `#68736D` | 4.55:1 | 次要文字、元信息 |
| `--yl-text-tertiary` | `#8B958E` | 2.86:1 | 禁用 / 装饰，**不承载信息** |
| `--yl-text-inverse` | `#FFFFFF` | 9.23:1（on Deep Sea） | 深底文字 |
| `--yl-text-inverse-2` | `#B5C9BB` | 5.29:1（on Deep Sea） | 深底次要文字 |
| `--yl-text-link` | `#33584A` | 7.36:1 | 链接 |
| `--yl-text-link-hover` | `#244F43` | 8.53:1 | 链接 hover |
| `--yl-text-accent` | `#8A6236` | 5.00:1 | 沙金文字（唯一合法值） |
| `--yl-text-danger` | `#8A4A3E` | 6.20:1 | 错误文字 |
| `--yl-text-success` | `#33584A` | 7.36:1 | 成功文字 |

数值按 sRGB 相对亮度计算并四舍五入到两位；改变背景后须重新计算，不能沿用此表。

### 2.7 Semantic · Border

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-border-subtle` | `#E9ECE7` | 列表分隔线 |
| `--yl-border-default` | `#DDE3DC` | 卡片描边 |
| `--yl-border-strong` | `#CBD4C9` | hover 描边 |
| `--yl-border-control` | `#7E8C82` | 输入框、可选控件 |
| `--yl-border-inverse` | `rgba(255,255,255,0.16)` | 深底分隔 |
| `--yl-border-accent` | `#C59A68` | 强调下划线 |

默认 `--yl-border-control` 在白色、纸色背景上分别约为 3.52:1、3.26:1。在雾色底上需要可辨认的边界时，使用 `--yl-action-secondary-border-hover`（约 3.98:1）。实际背景变化时需重新验证。

### 2.8 Semantic · Action

| Token | 值 | 状态 |
| --- | --- | --- |
| `--yl-action-primary` | `#244F43` | 默认 |
| `--yl-action-primary-hover` | `#1B3C33` | hover |
| `--yl-action-primary-active` | `#12261F` | active |
| `--yl-action-primary-fg` | `#FFFFFF` | 文字 |
| `--yl-action-primary-disabled` | `#DCE5DC` | 禁用底 |
| `--yl-action-secondary-bg` | `#FFFFFF` | 次按钮底 |
| `--yl-action-secondary-bg-hover` | `#F3F7F3` | 次按钮 hover |
| `--yl-action-secondary-border` | `#7E8C82` | 次按钮描边 |
| `--yl-action-secondary-border-hover` | `#737373` | 次按钮 hover / active 描边、雾色底控件描边 |
| `--yl-action-secondary-fg` | `#27332E` | 次按钮文字 |
| `--yl-action-ghost-fg` | `#33584A` | 文字按钮 |
| `--yl-action-ghost-bg-hover` | `rgba(36,79,67,0.06)` | 文字按钮 hover |
| `--yl-action-ghost-bg-active` | `rgba(36,79,67,0.10)` | 文字按钮 active |
| `--yl-action-danger` | `#A15A4C` | 危险操作文字 |
| `--yl-action-danger-hover` | `#8A4A3E` | 危险操作 hover |
| `--yl-action-danger-bg` | `#FAF1EE` | 危险操作 hover 底 |
| `--yl-action-disabled-fg` | `#8B958E` | 禁用文字 |
| `--yl-action-disabled-bg` | `#E9ECE7` | 禁用底 |

### 2.9 Semantic · Focus

| Token | 值 |
| --- | --- |
| `--yl-focus-ring` | `#737373` |
| `--yl-focus-ring-soft` | `#DADADA` |
| `--yl-focus-ring-offset` | `#F7F6F1` |
| `--yl-focus-width` | `2px` |
| `--yl-focus-offset` | `2px` |
| `--yl-shadow-focus` | `0 0 0 2px #DADADA` |

### 2.10 Semantic · Status

| 语义 | 前景 | 背景 | 使用场景 |
| --- | --- | --- | --- |
| Success | `#33584A` | `#E6EDE7` | 复习完成、保存成功 |
| Warning | `#8A6236` | `#F4EDE2` | 难度过高提示、复习积压 |
| Danger | `#8A4A3E` | `#F3E3DE` | 同步失败、删除确认 |
| Info | `#33584A` | `#E6EDE7` | 中性提示 |
| Neutral | `#5C6862` | `#E9ECE7` | 默认标签 |

> Success 与 Info 共用同一组颜色是刻意设计：避免引入「绿色 = 成功」的第三套绿。
>
> Neutral 的前景使用 `--yl-ink-2-strong`，在雾色底上为 4.88:1，满足普通文字的 4.5:1；`--yl-ink-2` 在同底上只有 4.13:1，不用于小字号标签。

### 2.11 Semantic · Mastery（掌握度）

| Token | 值 | 段位 |
| --- | --- | --- |
| `--yl-mastery-0` | `#DDE3DC` | 未填充 |
| `--yl-mastery-1` | `#B5C9BB` | 1 段 |
| `--yl-mastery-2` | `#8AA795` | 2 段 |
| `--yl-mastery-3` | `#42695A` | 3–4 段 |
| `--yl-mastery-4` | `#244F43` | 5 段（已掌握） |

### 2.12 Semantic · Chart

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-chart-1` | `#42695A` | 主序列 |
| `--yl-chart-2` | `#8AA795` | 次序列 |
| `--yl-chart-3` | `#C59A68` | 对比序列（最多 3 条） |
| `--yl-chart-grid` | `#DDE3DC` | 水平网格线 |
| `--yl-chart-baseline` | `#CBD4C9` | 基线 |
| `--yl-chart-fill-top` | `rgba(66,105,90,0.14)` | 面积填充顶部 |
| `--yl-chart-fill-bottom` | `rgba(66,105,90,0)` | 面积填充底部 |

### 2.13 Semantic · Analysis（句子与证据）

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-syntax-main` | `#42695A` | 主干标记与结构主线 |
| `--yl-syntax-modifier` | `#A87F52` | 从句与修饰标记 |
| `--yl-syntax-connector` | `#68736D` | 连接与逻辑词 |
| `--yl-analysis-generated-bg` | `#F3F7F3` | 生成内容标记底 |
| `--yl-analysis-evidence-border` | `#CBD4C9` | 原文证据引用线 |

组件层继续提供 `--yl-syntax-main-stroke`、`--yl-syntax-modifier-stroke`、`--yl-syntax-tree-line` 与 `--yl-evidence-quote-border`。前三色只承担结构区分，必须同时保留 `MAIN`、`RELATIVE`、`ADVERBIAL`、`PARALLEL` 等文字标签。

### 2.14 Semantic · Highlight（阅读标记）

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-reader-selection` | `rgba(82,121,102,0.20)` | 文本选区 |
| `--yl-hl-hover-bg` | `rgba(197,154,104,0.18)` | 单词 hover 底 |
| `--yl-hl-hover-underline` | `rgba(197,154,104,0.60)` | 单词 hover 下划线 |
| `--yl-hl-saved-underline` | `#B5C9BB` | 已加入生词本 |
| `--yl-hl-saved-underline-hover` | `#527966` | 已加入 hover |
| `--yl-hl-active-bg` | `#E6EDE7` | 浮层打开中的词 |

### 2.15 阅读主题（非应用主题）

| Token | paper | white | night（预留） |
| --- | --- | --- | --- |
| `--yl-reader-bg` | `#F7F6F1` | `#FFFFFF` | `#161C19` |
| `--yl-reader-text` | `#27332E` | `#27332E` | `#E4EAE4` |
| `--yl-reader-text-secondary` | `#68736D` | `#68736D` | `#9AA69E` |
| `--yl-hl-saved-underline` | `#B5C9BB` | `#B5C9BB` | `#527966` |

### 2.16 应用深色模式

| Token | 值 |
| --- | --- |
| `--yl-surface-canvas` | `#141A17` |
| `--yl-surface-raised` | `#1A211D` |
| `--yl-surface-sunken` | `#101512` |
| `--yl-surface-muted` | `#222B26` |
| `--yl-text-primary` | `#E6EDE7` |
| `--yl-text-secondary` | `#A3AFA7` |
| `--yl-text-tertiary` | `#6E7A72` |
| `--yl-border-default` | `#2C3630` |
| `--yl-border-control` | `#718479` |
| `--yl-action-primary` | `#B5C9BB` |
| `--yl-action-primary-fg` | `#12261F` |
| `--yl-focus-ring` | `#B7B7B7` |

### 2.17 高对比模式（无障碍兜底）

`<html data-contrast="high">`

| Token | 默认 | 高对比 |
| --- | --- | --- |
| `--yl-text-secondary` | `#68736D` | `#4C574F` |
| `--yl-border-default` | `#DDE3DC` | `#AEB9AE` |
| `--yl-border-control` | `#7E8C82` | `#4C574F` |
| `--yl-focus-ring` | `#737373` | `#3F3F3F` |
| `--yl-focus-width` | `2px` | `3px` |
| `--yl-hl-saved-underline` | `#B5C9BB` | `#33584A` |

---

## 3. Typography Tokens

### 3.1 字体族

| Token | 值 |
| --- | --- |
| `--yl-font-serif` | `"Source Serif 4", "Source Serif Pro", "Iowan Old Style", Georgia, "Songti SC", "Noto Serif CJK SC", "SimSun", serif` |
| `--yl-font-sans` | `Inter, "Noto Sans SC", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", "Segoe UI", system-ui, sans-serif` |
| `--yl-font-mono` | `"JetBrains Mono", "SFMono-Regular", ui-monospace, Consolas, monospace` |

字重：`--yl-weight-regular: 400` · `--yl-weight-medium: 500` · `--yl-weight-semibold: 600`

### 3.2 字号 / 行高 / 字距 / 字重

| Token 组 | size | line-height | letter-spacing | weight | family |
| --- | --- | --- | --- | --- | --- |
| `display-xl` | 64px | 72px | -0.025em | 400 | Serif |
| `display-l` | 52px | 60px | -0.020em | 400 | Serif |
| `display-m` | 40px | 48px | -0.018em | 400 | Serif |
| `h1` | 34px | 44px | -0.012em | 600 | Serif |
| `h2` | 26px | 36px | -0.010em | 600 | Serif |
| `h3` | 21px | 30px | -0.005em | 600 | Sans |
| `h4` | 17px | 26px | 0 | 600 | Sans |
| `body-l` | 17px | 28px | 0 | 400 | Sans |
| `body` | 15px | 24px | +0.005em | 400 | Sans |
| `body-s` | 13px | 20px | +0.008em | 400 | Sans |
| `caption` | 12px | 18px | +0.010em | 400 | Sans |
| `label` | 11px | 16px | +0.120em | 600 | Sans |
| `button` | 14px | 20px | +0.010em | 500 | Sans |

### 3.3 Article（阅读正文）

| Token | 值 |
| --- | --- |
| `--yl-text-article-lead-size` | 21px |
| `--yl-text-article-lead-lh` | 34px |
| `--yl-text-article-lead-weight` | 400 |
| `--yl-text-article-size` | 19px |
| `--yl-text-article-lh` | 32px |
| `--yl-text-article-ls` | 0 |
| `--yl-text-article-size-cjk` | 18px |
| `--yl-text-article-lh-cjk` | 34px |
| `--yl-text-article-ls-cjk` | 0.01em |
| `--yl-text-article-h2-size` | 26px |
| `--yl-text-article-h2-lh` | 38px |
| `--yl-text-article-h2-weight` | 600 |
| `--yl-text-article-quote-size` | 20px |
| `--yl-text-article-quote-lh` | 34px |

### 3.4 排版宽度

| Token | 值 |
| --- | --- |
| `--yl-measure-reading` | 700px |
| `--yl-measure-reading-min` | 640px |
| `--yl-measure-reading-max` | 760px |
| `--yl-measure-narrow` | 560px |

### 3.5 移动端下的字号覆盖

Token 本身不随断点变化；页面在 `<768` 使用以下覆盖（Tailwind `max-md:` 或 CSS 媒体查询）：

| 桌面 Token | 移动值 |
| --- | --- |
| `display-xl` 64/72 | 40/48 |
| `display-l` 52/60 | 34/42 |
| `display-m` 40/48 | 30/38 |
| `h1` 34/44 | 28/36 |
| `h2` 26/36 | 23/32 |
| `article-body` 19/32 | 17/30 |
| `article-lead` 21/34 | 18/30 |

---

## 4. Spacing Tokens

| Token | 值 | Tailwind | 典型用途 |
| --- | --- | --- | --- |
| `--yl-space-0` | 0 | `p-0` | — |
| `--yl-space-1` | 4px | `p-1` | 图标微调 |
| `--yl-space-2` | 8px | `p-2` | 紧凑间距 |
| `--yl-space-3` | 12px | `p-3` | 表单内间距 |
| `--yl-space-4` | 16px | `p-4` | 组件默认内边距 |
| `--yl-space-5` | 20px | `p-5` | 卡片内边距（小） |
| `--yl-space-6` | 24px | `p-6` | 卡片内边距、段间距 |
| `--yl-space-8` | 32px | `p-8` | 分组间距 |
| `--yl-space-10` | 40px | `p-10` | 区块间距（紧凑） |
| `--yl-space-12` | 48px | `p-12` | 区块间距 |
| `--yl-space-16` | 64px | `p-16` | 大区块间距 |
| `--yl-space-20` | 80px | `p-20` | 章节间距 |
| `--yl-space-24` | 96px | `p-24` | 首页大留白 |
| `--yl-space-32` | 128px | `p-32` | 落地页级留白 |

> Tailwind 默认 `spacing` 已是 4px 基准，可直接覆盖为上述 key，保证 `p-5 = 20px`、`p-10 = 40px` 等一致。

---

## 5. Radius Tokens

| Token | 值 | Tailwind | 用途 |
| --- | --- | --- | --- |
| `--yl-radius-xs` | 2px | `rounded-xs` | 热力格、小标记 |
| `--yl-radius-sm` | 4px | `rounded-sm` | Badge、缩略图 |
| `--yl-radius-md` | 6px | `rounded-md` | 按钮、输入框、菜单项 |
| `--yl-radius-lg` | 8px | `rounded-lg` | 卡片、浮层、工具条 |
| `--yl-radius-xl` | 12px | `rounded-xl` | Dialog、复习卡片 |
| `--yl-radius-2xl` | 16px | `rounded-2xl` | 大媒体容器 |
| `--yl-radius-full` | 9999px | `rounded-full` | 头像、进度条 |

**使用上限**：一个页面内出现的圆角种类 ≤ 3 种。

---

## 6. Border Tokens

| Token | 值 |
| --- | --- |
| `--yl-border-subtle` | `1px solid #E9ECE7` |
| `--yl-border-default` | `1px solid #DDE3DC` |
| `--yl-border-strong` | `1px solid #CBD4C9` |
| `--yl-border-control` | `1px solid #7E8C82` |
| `--yl-border-inverse` | `1px solid rgba(255,255,255,0.16)` |
| `--yl-border-accent` | `1px solid #C59A68` |

焦点环使用 `outline: 2px solid var(--yl-focus-ring)`，按钮和链接偏移 2px，输入框偏移 -2px。

---

## 7. Shadow Tokens

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-shadow-0` | `none` | 静态卡片默认 |
| `--yl-shadow-1` | `0 1px 2px rgba(23,38,31,.04), 0 1px 1px rgba(23,38,31,.03)` | 卡片 hover |
| `--yl-shadow-2` | `0 2px 6px rgba(23,38,31,.05), 0 1px 2px rgba(23,38,31,.04)` | 复习卡片、sticky |
| `--yl-shadow-3` | `0 8px 24px rgba(23,38,31,.07), 0 2px 6px rgba(23,38,31,.04)` | Popover / Toolbar / Dropdown |
| `--yl-shadow-4` | `0 16px 48px rgba(23,38,31,.09), 0 4px 12px rgba(23,38,31,.05)` | Dialog / Drawer |
| `--yl-shadow-focus` | `0 0 0 2px #DADADA` | 辅助焦点阴影 |

**规则**：阴影色相固定为 `rgba(23,38,31,·)`（绿调近黑）；禁止 `0 25px 50px` 级别扩散；禁止彩色阴影。

---

## 8. Motion Tokens

### 8.1 Duration

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-duration-instant` | 80ms | 消失、按下 |
| `--yl-duration-fast` | 120ms | hover、tooltip、单词选中 |
| `--yl-duration-base` | 160ms | 浮层、状态切换 |
| `--yl-duration-dialog` | 200ms | 对话框进入 |
| `--yl-duration-slow` | 240ms | Drawer、页面进入 |
| `--yl-duration-deliberate` | 320ms | 完成态总览 |

### 8.2 Easing

| Token | 值 |
| --- | --- |
| `--yl-ease-standard` | `cubic-bezier(0.20, 0, 0, 1)` |
| `--yl-ease-out` | `cubic-bezier(0.16, 1, 0.30, 1)` |
| `--yl-ease-in-out` | `cubic-bezier(0.40, 0, 0.20, 1)` |
| `--yl-ease-tide` | `cubic-bezier(0.33, 0, 0.12, 1)` |

### 8.3 组合 Token

| Token | 值 |
| --- | --- |
| `--yl-motion-hover` | `120ms cubic-bezier(0.20, 0, 0, 1)` |
| `--yl-motion-enter` | `160ms cubic-bezier(0.16, 1, 0.30, 1)` |
| `--yl-motion-exit` | `120ms cubic-bezier(0.40, 0, 0.20, 1)` |
| `--yl-motion-overlay` | `240ms cubic-bezier(0.33, 0, 0.12, 1)` |
| `--yl-motion-dialog` | `200ms cubic-bezier(0.16, 1, 0.30, 1)` |
| `--yl-motion-page` | `240ms cubic-bezier(0.16, 1, 0.30, 1)` |
| `--yl-motion-page-exit` | `120ms cubic-bezier(0.40, 0, 0.20, 1)` |

一级页面的内容区进入使用 `--yl-motion-enter`。专注面进入使用 `--yl-motion-page`，页面退出使用 `--yl-motion-page-exit`。转场类型与适用场景见[设计语言 §7.6](./design-language.md#76-页面切换)。

### 8.4 降级

`prefers-reduced-motion: reduce` 时全部 duration 置为 `1ms`（见 tokens.css §13）。

---

## 9. Layout & Breakpoint Tokens

### 9.1 容器

| Token | 值 | 用途 |
| --- | --- | --- |
| `--yl-container-reading` | 700px | 文章正文 |
| `--yl-container-content` | 1120px | 页面默认容器 |
| `--yl-container-wide` | 1280px | 发现页视觉容器 |
| `--yl-container-full` | 1440px | 页面最大宽度 |

### 9.2 边距与栅格

| Token | 值 |
| --- | --- |
| `--yl-gutter-mobile` | 20px |
| `--yl-gutter-tablet` | 32px |
| `--yl-gutter-desktop` | 40px |
| `--yl-gutter-wide` | 48px |
| `--yl-grid-columns` | 12 |
| `--yl-grid-gap-mobile` | 20px |
| `--yl-grid-gap-tablet` | 24px |
| `--yl-grid-gap-desktop` | 32px |

### 9.3 固定尺寸

| Token | 值 |
| --- | --- |
| `--yl-header-height-mobile` | 56px |
| `--yl-header-height-tablet` | 64px |
| `--yl-header-height-desktop` | 72px |
| `--yl-reader-bar-height` | 56px |
| `--yl-marginalia-width` | 420px |
| `--yl-toc-width` | 220px |
| `--yl-panel-width` | 480px |
| `--yl-tap-target-min` | 44px |

### 9.4 断点

| Token | min-width | Tailwind 前缀 |
| --- | --- | --- |
| `xs` | 0 | 无 |
| `sm` | 480px | `sm:` |
| `md` | 768px | `md:` |
| `lg` | 1024px | `lg:` |
| `xl` | 1280px | `xl:` |
| `2xl` | 1536px | `2xl:` |

### 9.5 Z-index

| Token | 值 |
| --- | --- |
| `--yl-z-base` | 0 |
| `--yl-z-raised` | 10 |
| `--yl-z-sticky` | 100 |
| `--yl-z-header` | 200 |
| `--yl-z-dropdown` | 300 |
| `--yl-z-scrim` | 400 |
| `--yl-z-modal` | 500 |
| `--yl-z-drawer` | 550 |
| `--yl-z-popover` | 600 |
| `--yl-z-toast` | 700 |
| `--yl-z-tooltip` | 800 |

---

## 10. shadcn/ui 桥接层

shadcn/ui 组件依赖标准的 HSL 三元组变量（无 `hsl()` 包裹）。以下为 Yuelane 的桥接值，直接覆盖 `globals.css` 中的 `:root`。

```css
:root {
  /* 基础面 */
  --background: 50 27% 96%;          /* #F7F6F1 Paper */
  --foreground: 155 13% 18%;         /* #27332E Ink */

  --card: 0 0% 100%;                 /* #FFFFFF */
  --card-foreground: 155 13% 18%;

  --popover: 0 0% 100%;
  --popover-foreground: 155 13% 18%;

  /* 主色 */
  --primary: 163 37% 23%;            /* #244F43 Deep Sea */
  --primary-foreground: 0 0% 100%;

  --secondary: 129 16% 92%;          /* #E6EDE7 */
  --secondary-foreground: 157 27% 27%; /* #33584A */

  /* 中性 */
  --muted: 96 12% 92%;               /* #E9ECE7 Fog */
  --muted-foreground: 147 5% 43%;    /* #68736D */
  --accent: 160 18% 86%;             /* hover 面 */
  --accent-foreground: 155 13% 18%;

  /* 语义 */
  --destructive: 10 38% 39%;         /* #8A4A3E */
  --destructive-foreground: 0 0% 100%;

  /* 线与焦点 */
  --border: 111 11% 88%;             /* #DDE3DC */
  --input: 137 6% 52%;               /* #7E8C82 */
  --ring: 0 0% 45%;                  /* #737373 */

  /* 圆角与图表 */
  --radius: 6px;
  --chart-1: 157 23% 34%;            /* #42695A */
  --chart-2: 138 16% 75%;            /* #B5C9BB */
  --chart-3: 32 45% 59%;             /* #C59A68 */
  --chart-4: 147 5% 43%;
  --chart-5: 111 11% 88%;
}

[data-theme="dark"] {
  --background: 150 12% 9%;
  --foreground: 129 16% 92%;
  --card: 150 12% 11%;
  --card-foreground: 129 16% 92%;
  --popover: 150 12% 13%;
  --popover-foreground: 129 16% 92%;
  --primary: 132 18% 75%;
  --primary-foreground: 158 35% 11%;
  --secondary: 150 12% 15%;
  --secondary-foreground: 132 18% 75%;
  --muted: 150 12% 15%;
  --muted-foreground: 140 8% 64%;
  --accent: 150 12% 17%;
  --accent-foreground: 129 16% 92%;
  --destructive: 10 38% 55%;
  --destructive-foreground: 158 35% 11%;
  --border: 150 10% 19%;
  --input: 150 10% 26%;
  --ring: 132 18% 75%;
}
```

---

## 11. Tailwind 主题映射

以下为推荐映射示例（Tailwind v3 语法；v4 用 `@theme` 等价声明），不是当前仓库配置的镜像。实际文件是 [`frontend/tailwind.config.cjs`](../frontend/tailwind.config.cjs)，目前仅映射部分颜色和字体；新增类名前先确认实际配置并按需同步。示例使用 `theme.extend`，会保留 Tailwind 的其他默认值，不能单靠该片段保证间距、圆角或字号白名单。

```ts
import type { Config } from "tailwindcss";

export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    screens: {
      sm: "480px",
      md: "768px",
      lg: "1024px",
      xl: "1280px",
      "2xl": "1536px",
    },
    extend: {
      colors: {
        // —— 语义层（业务唯一允许使用的颜色）——
        surface: {
          canvas: "var(--yl-surface-canvas)",
          raised: "var(--yl-surface-raised)",
          sunken: "var(--yl-surface-sunken)",
          muted: "var(--yl-surface-muted)",
          subtle: "var(--yl-surface-subtle)",
          inverse: "var(--yl-surface-inverse)",
          hover: "var(--yl-surface-hover)",
          active: "var(--yl-surface-active)",
          selected: "var(--yl-surface-selected)",
        },
        text: {
          primary: "var(--yl-text-primary)",
          secondary: "var(--yl-text-secondary)",
          tertiary: "var(--yl-text-tertiary)",
          inverse: "var(--yl-text-inverse)",
          "inverse-2": "var(--yl-text-inverse-2)",
          link: "var(--yl-text-link)",
          accent: "var(--yl-text-accent)",
          danger: "var(--yl-text-danger)",
        },
        line: {
          subtle: "var(--yl-border-subtle)",
          DEFAULT: "var(--yl-border-default)",
          strong: "var(--yl-border-strong)",
          control: "var(--yl-border-control)",
        },
        action: {
          primary: "var(--yl-action-primary)",
          "primary-hover": "var(--yl-action-primary-hover)",
          "primary-active": "var(--yl-action-primary-active)",
          secondary: "var(--yl-action-secondary-bg)",
          ghost: "var(--yl-action-ghost-fg)",
          danger: "var(--yl-action-danger)",
        },
        syntax: {
          main: "var(--yl-syntax-main)",
          modifier: "var(--yl-syntax-modifier)",
          connector: "var(--yl-syntax-connector)",
        },
      },
      fontFamily: {
        serif: "var(--yl-font-serif)",
        sans: "var(--yl-font-sans)",
        mono: "var(--yl-font-mono)",
      },
      fontSize: {
        "display-xl": ["64px", { lineHeight: "72px", letterSpacing: "-0.025em" }],
        "display-l": ["52px", { lineHeight: "60px", letterSpacing: "-0.02em" }],
        "display-m": ["40px", { lineHeight: "48px", letterSpacing: "-0.018em" }],
        h1: ["34px", { lineHeight: "44px", letterSpacing: "-0.012em", fontWeight: "600" }],
        h2: ["26px", { lineHeight: "36px", letterSpacing: "-0.01em", fontWeight: "600" }],
        h3: ["21px", { lineHeight: "30px", letterSpacing: "-0.005em", fontWeight: "600" }],
        h4: ["17px", { lineHeight: "26px", fontWeight: "600" }],
        "body-l": ["17px", { lineHeight: "28px" }],
        body: ["15px", { lineHeight: "24px", letterSpacing: "0.005em" }],
        "body-s": ["13px", { lineHeight: "20px", letterSpacing: "0.008em" }],
        caption: ["12px", { lineHeight: "18px", letterSpacing: "0.01em" }],
        label: ["11px", { lineHeight: "16px", letterSpacing: "0.12em", fontWeight: "600" }],
        button: ["14px", { lineHeight: "20px", letterSpacing: "0.01em", fontWeight: "500" }],
        article: ["19px", { lineHeight: "32px" }],
        "article-lead": ["21px", { lineHeight: "34px" }],
        "article-h2": ["26px", { lineHeight: "38px", fontWeight: "600" }],
      },
      spacing: {
        px: "1px", 0: "0", 1: "4px", 2: "8px", 3: "12px", 4: "16px",
        5: "20px", 6: "24px", 8: "32px", 10: "40px", 12: "48px",
        16: "64px", 20: "80px", 24: "96px", 32: "128px",
      },
      borderRadius: {
        xs: "2px", sm: "4px", md: "6px", lg: "8px", xl: "12px",
        "2xl": "16px", full: "9999px",
      },
      boxShadow: {
        0: "none",
        1: "0 1px 2px rgba(23,38,31,.04), 0 1px 1px rgba(23,38,31,.03)",
        2: "0 2px 6px rgba(23,38,31,.05), 0 1px 2px rgba(23,38,31,.04)",
        3: "0 8px 24px rgba(23,38,31,.07), 0 2px 6px rgba(23,38,31,.04)",
        4: "0 16px 48px rgba(23,38,31,.09), 0 4px 12px rgba(23,38,31,.05)",
        focus: "0 0 0 2px var(--yl-focus-ring-soft)",
      },
      maxWidth: {
        reading: "var(--yl-container-reading)",
        content: "var(--yl-container-content)",
        wide: "var(--yl-container-wide)",
        page: "var(--yl-container-full)",
      },
      transitionTimingFunction: {
        standard: "cubic-bezier(0.20, 0, 0, 1)",
        out: "cubic-bezier(0.16, 1, 0.30, 1)",
        "in-out": "cubic-bezier(0.40, 0, 0.20, 1)",
        tide: "cubic-bezier(0.33, 0, 0.12, 1)",
      },
      transitionDuration: {
        instant: "80ms", fast: "120ms", base: "160ms",
        slow: "240ms", deliberate: "320ms",
      },
    },
  },
  plugins: [],
} satisfies Config;
```

**注意**：上述颜色使用 `var(--yl-*)` 而非 `hsl(var(--*))`，因此不支持 Tailwind 的透明度修饰符（如 `bg-surface-raised/50`）。需要透明度时使用 `bg-[color:var(--yl-surface-scrim)]` 或直接使用已定义的语义色。

---

## 12. 使用规则与校验

### 12.1 允许 / 禁止

| 场景 | 允许 | 禁止 |
| --- | --- | --- |
| 颜色 | `bg-surface-canvas` `text-primary` | `bg-[#F7F6F1]` `text-[#244F43]` |
| 间距 | `p-6` `gap-8` `mt-12` | `p-[18px]` `mt-[30px]` |
| 圆角 | `rounded-md` `rounded-lg` | `rounded-[10px]` `rounded-3xl` |
| 字体 | `font-serif` `text-h1` | `text-[34px] font-bold` |
| 阴影 | `shadow-2` `shadow-3` | `shadow-xl` `shadow-2xl` |
| 动效 | `duration-base ease-standard` | `duration-700` `ease-bounce` |

### 12.2 自动校验建议

以下是从仓库根目录运行的排查命令，需要本机安装 `rg`。结果可能包含注释或展示用例，须人工判断；这些搜索不能证明对比度、响应式或无障碍全部合格。`rg` 找不到匹配时退出码为 1，CI 接入时应区分「无匹配」和命令错误。`frontend/index.html` 的 `theme-color` 当前含固定色值，也应纳入审查并与语义 Token 保持一致，不能默认为已豁免。

```bash
# 业务源码与 HTML 中的十六进制色值（展示资源不在搜索范围内）
rg -n -g '*.tsx' -g '*.css' -g '*.html' -- '#[0-9A-Fa-f]{3,8}' frontend/src frontend/index.html

# 业务源码对 primitive 的直接引用
rg -n -g '*.tsx' -g '*.css' -- '--yl-(sea|sand|coral)-[0-9]+|--yl-(paper|white|fog|mist|ink(-[0-9]+)?|border|border-mid|border-ctl)([^A-Za-z0-9_-]|$)' frontend/src

# 非规范的 Tailwind 任意值及大圆角候选
rg -n -g '*.tsx' -- '\[[0-9]+px\]|\[#[0-9A-Fa-f]{6}\]|rounded-(3xl|\[[0-9]+px\])' frontend/src
```

### 12.3 Token 变更流程

1. 在本文档新增 / 修改 Token 行。
2. 同步修改 `design-system/tokens.css`。
3. 若涉及 Tailwind 类名，同步修改实际的 `frontend/tailwind.config.cjs`。
4. 更新 `design-system/index.html` 展示。
5. 在 PR 描述中说明：影响范围、对比度是否达标、是否影响既有页面。

> 检查相关文档、CSS、实际映射及展示是否一致；不适用的步骤需说明原因。

---

## 附录：Token 数量

按 `tokens.css` 的默认 `:root` 声明块去重统计；主题和减少动效中的重复覆盖不重复计数。Border 已包含在 Semantic 中，不再单独累计。修改 Token 后应重新统计，而不是依赖固定数字。

| 类别 | 数量 |
| --- | --- |
| Color Primitive | 38 |
| Semantic（含 Border） | 78 |
| Typography | 76 |
| Spacing | 14 |
| Radius | 7 |
| Shadow | 6 |
| Motion | 17 |
| Layout / Z-index | 31 |
| Component（含 Reader、Heatmap 与 Analysis） | 65 |
| **合计** | **330** |

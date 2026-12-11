---
name: paper-reading-protocol
description: 按固定六段顺序把一篇论文读成可核对的中文笔记：题录与期刊指标（影响因子、中科院分区）、摘要、研究背景、研究内容、算法/模型专章（作用与输入输出、架构图与逐模块数据流走查、数据来源与划分统计、创新点、训练方式）、结果；含论文原图抽取与交付自检。用于读论文、精读、拆解模型架构、整理数据集与训练细节；不用于全文翻译、模拟审稿、引用核查或证据链打分。
---

# 论文阅读协议

把一篇论文按固定顺序拆成可核对的中文笔记。顺序固定、数字有出处、没写就标「未报告」——这三点比篇幅重要。

脚本位于本 skill 目录。先解析 `SKILL_DIR`（本 `SKILL.md` 所在目录），再把脚本按 `"$SKILL_DIR/scripts/xxx.py"` 调用；不要假设当前工作目录。

## 适用边界

- 适用：单篇论文精读、组会/复现前通读、模型方法拆解、数据集与训练细节整理。
- 不适用：全文翻译（`nature-reader`）、模拟审稿（`nature-reviewer`）、引用核对（`nature-ref-verifier`）、证据链打分卡（`nature-paper-card`）。
- 输出语言：中文；模型名、模块名、指标名、数据集名保留英文原文。

## 0. 输入判定

| 输入 | 动作 |
|---|---|
| PDF 路径 | 直接用；先跑 `pdf_outline.py` 拿页数、章节、图表清单 |
| DOI / arXiv 链接 | 先取全文 PDF（`nature-downloader` 或 `web_fetch`）；取不到则降级并说明 |
| 粘贴的正文 | 按粘贴范围读；缺图表处标「材料不足」 |
| 只有标题 | 先问一次要 PDF/DOI；仍没有就只产题录+摘要级笔记，开头写明范围 |

在 `note.md` 开头写清「材料范围」：全文 / 仅正文 / 仅摘要。范围外的内容一律标「材料不足，未评」，不得推测补全。

## 1. 建立目录

```
paper-notes/{年份}-{第一作者姓}-{关键词}/
├── note.md
└── figures/
```

`note.md` frontmatter 至少含：`title`、`authors`、`journal`、`year`、`doi`、`url`（原文可点击链接，必须以 http(s) 开头）、`type`（`model` / `experiment` / `clinical` / `survey` / `other`）、`source_scope`、`verified_at`。

## 2. 先出地图，再逐节读

1. `python3 "$SKILL_DIR/scripts/pdf_outline.py" <pdf> --out outline.json`，得到页数、章节标题、图/表题注清单。
2. 从图表清单里圈出承载结论的关键图：架构图、主结果表、第一张图。
3. 逐节读对应页，边读边记页码锚点；**不凭记忆写**。

## 3. 六节产出（顺序不可调换）

### 3.1 题录与期刊

表格化：题目 | 期刊（全称/缩写）| 年份卷期 | **原文链接（DOI 或出版商 URL，可点击）** | 影响因子（年度+口径+来源）| 中科院分区（版本+大类/小类+是否 Top）| 第一作者机构 | 通讯作者机构 | 文章类型。
流程见 [references/journal-metrics.md](references/journal-metrics.md)。查不到写「未核实（检索日期，来源）」；**禁止填记忆值**。

**原文链接**：优先用 `https://doi.org/<DOI>`；预印本用 bioRxiv/arXiv 的 DOI 链接；链接必须与 frontmatter 的 `url` 一致，且能在浏览器打开。

### 3.2 摘要

3–6 句，保留原文数字（样本量、指标值、提升幅度）。只压缩不改写。

### 3.3 研究背景

三段：领域现状 → 前作做不到什么（带作者原话锚点与页码）→ 本文要解决的问题。不写教科书式科普，不引入材料外文献。

### 3.4 研究内容

- **第一行固定写「任务与 IO」一句话**，格式：`**任务与 IO**：做 X，输入 A 和 B，输出 C（写明输出形式：0/1 二分类、概率、矩阵、集合、排序列表）`。模型类与非模型类论文都必须写；模型类的 5.1 是对这句话的展开。
- 再用 1–3 句说清：怎么证明有效、关键设计是什么。
- 贡献清单只列作者明确主张的贡献；逐条对照 §6 结果，无证据支撑的标「作者声称，结果未验证」。

### 3.5 算法/AI/模型专章（按 `type` 判定）

- 适用：提出或使用模型/算法做推断、预测、生成、表征学习。
- 不适用（实验类/临床类/综述）：写「不适用：本文类型为 X」，用 1–2 句交代其方法学主体（实验设计/统计方法），直接进入 §6。
- 五小节逐项按 [references/model-chapter.md](references/model-chapter.md) 的模板填：

| 小节 | 必须回答 |
|---|---|
| 5.1 作用与输入输出 | 模型在论文里承担什么角色；输入是什么（模态/形状/单位）；输出是什么（任务类型/输出空间） |
| 5.2 架构 | 贴论文原图；逐模块给出输入输出形状与关键超参；再走一遍数据流 |
| 5.3 数据 | 来源、规模、分布、划分（数量+比例+依据）、统计信息表 |
| 5.4 创新点 | 与最近的对照方法逐条 diff，而不是抄「我们首次提出」 |
| 5.5 训练方式 | 损失、优化器、学习率与调度、batch/epoch、硬件、预训练权重、增强、种子、超参搜索 |

### 3.6 结果部分

- 主表：实验设置 | 指标 | 本文 | 最强基线 | Δ | 来源（表X/图Y）
- 消融：去掉哪个模块 → 掉多少 → 判断它是否 load-bearing
- 效率/成本：参数量、FLOPs、时延、显存（如报告）
- 失败与边界：作者承认的局限 + 数据能支持的结论边界
- 每条结论后标锚点，只写到证据覆盖的范围，不外推。

## 4. 模型图（强制）

```
python3 "$SKILL_DIR/scripts/extract_figures.py" <pdf> --outdir figures/ --caption "Fig. 1"
```

- 抽完必须用 `read_image` 目视校验：坐标轴、图例、子图编号、图注是否完整。
- 裁歪或缺失 → 改整页渲染，图注写「整页截图」。
- 图注格式：`![Fig. 3 架构图（论文原图，p.5）](figures/fig3.png)`
- 禁止重绘、重排、补字。要画自己的示意图，另存 `figures/redrawn-*.png` 并在图注写「非原文，作者重绘」。

详见 [references/figure-extraction.md](references/figure-extraction.md)。

## 5. 数据流走查（强制，仅模型类）

取一条真实样本，从原始输入走到最终输出，逐模块给形状与数值；作者没给的标「推断」，差一个量级的要复核。模板见 [references/model-chapter.md](references/model-chapter.md)。

## 6. 期刊指标核验（独立一步，联网）

流程与写法见 [references/journal-metrics.md](references/journal-metrics.md)。要点：

- IF 必须带年份与口径（JCR 年度报告；2 年 vs 5 年）。
- 中科院分区必须带版本年份（分区表逐年发布，跨年不可混用）。
- 机构按原文署名：第一作者的第一个单位、通讯作者（通常 `*`）的单位。
- 查不到就整行写「未核实」，附检索日期与来源；不留空、不猜。

## 7. 交付自检（必过）

```
python3 "$SKILL_DIR/scripts/check_note.py" note.md
```

检查：六节齐全、模型类含 5.1–5.5、`figures/` 引用文件存在、无 TODO/待补充、指标段含年份与来源、结论带表图锚点。
FAIL 就修，不要交付半成品。

## 8. 禁止清单

1. 用记忆填 IF、分区、机构、超参。
2. 编造论文没报告的数值，尤其是张量形状与训练细节。
3. 把「作者声称」写成「已证明」。
4. 为凑篇幅复述摘要或写科普。
5. 引入材料之外的论文与方法。
6. 重绘架构图冒充原图。
7. 跳过模型图与数据流走查。
8. 把不同年份、不同口径的指标写在同一行。
9. 结果部分只写「效果显著」而不给数字与锚点。
10. 交付未通过 `check_note.py` 的笔记。

## 文件索引

| 文件 | 何时读 |
|---|---|
| [references/journal-metrics.md](references/journal-metrics.md) | 每次做题录与指标核验 |
| [references/model-chapter.md](references/model-chapter.md) | 模型类论文的 5.1–5.5、数据流模板 |
| [references/section-protocol.md](references/section-protocol.md) | 3.2–3.4、3.6 的详略与写法标准 |
| [references/figure-extraction.md](references/figure-extraction.md) | 抽图失败、图跨栏/跨页、矢量图 |
| [references/output-template.md](references/output-template.md) | 落笔前复制骨架 |
| `scripts/pdf_outline.py` | §2 出地图 |
| `scripts/extract_figures.py` | §4 抽图 |
| `scripts/check_note.py` | §7 自检 |
| [examples/example-note.md](examples/example-note.md) | 不确定详略时对照（有则参考） |

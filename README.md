# Literature Skills · 文献技能集

个人在用的 [DeepSeek Harness](https://github.com/deepseek-ai/dsh)（以及任何兼容 `SKILL.md` 的 agent）文献类技能合集：论文精读、文献检索、阅读笔记、引用核对。

目前包含 1 个技能，后续按需往里加。

每个技能是一个独立目录，拷进 `$DSH_HOME/skills/` 或项目的 `.dsh/skills/` 即可使用。

| 技能 | 用途 |
|---|---|
| [paper-reading-protocol](paper-reading-protocol/) | 按固定六段顺序把论文读成可核对的中文笔记，含原图抽取与交付自检 |

---

## paper-reading-protocol

**一句话**：把一篇论文按你固定的顺序拆成可核对的中文笔记——顺序固定、数字有出处、没写就标「未报告」。

适用：单篇精读、组会/复现前通读、模型方法拆解、数据集与训练细节整理。

不适用：全文翻译（用 `nature-reader`）、模拟审稿（`nature-reviewer`）、引用核对（`nature-ref-verifier`）、证据链打分卡（`nature-paper-card`）。

### 六节输出

1. **题录与期刊**：**原文链接（DOI/出版商 URL）**、期刊全称/缩写、年份卷期、影响因子（年度+口径+来源）、中科院分区（版本+大类/小类/Top）、一作与通讯机构
2. **摘要**：3–6 句，保留原文数字
3. **研究背景**：领域现状 → 前作做不到什么（带页码锚点）→ 本文要解决的问题
4. **研究内容**：**第一行「任务与 IO」一句话（做 X，输入 A 和 B，输出 C）** + 贡献清单（逐条对照结果）
5. **算法/模型专章**（模型类论文）
   - 5.1 作用与输入输出（模态/形状/输出空间/监督信号）
   - 5.2 架构：**贴论文原图** + 逐模块形状表 + 一条真实样本的**数据流走查**
   - 5.3 数据：来源、规模、分布、划分、统计信息、泄漏检查
   - 5.4 创新点：与对照方法逐条 diff，而不是抄「我们首次提出」
   - 5.5 训练方式：损失、优化器、学习率、硬件、增强、种子、超参搜索
6. **结果部分**：主表（指标/基线/Δ）、消融、效率成本、失败与边界

### 三条铁律

- 每个数字带来源（表X / 图Y / 页码）
- 论文没写就写「未报告」，不补常识值
- 指标必须带年份与口径；查不到写「未核实（检索日期，来源）」

### 安装

```bash
git clone git@github.com:YongQiangZhou997/literature-skills.git
cp -r literature-skills/paper-reading-protocol ~/.dsh/skills/
```

或放到某个项目里：

```bash
cp -r literature-skills/paper-reading-protocol <your-project>/.dsh/skills/
```

DSH 的扫描顺序：项目 `.dsh/skills` → 项目 `.agents/skills` → 自定义目录 → `$DSH_HOME/skills` → `~/.agents/skills`。同名按优先级取第一个。

### 用法

```
> 读一下 /path/to/paper.pdf，按我的习惯整理
> 帮我精读这篇，模型架构和数据划分都拆开
> 这篇的 few-shot 数据怎么划分的？统计信息列一下
```

输出目录：

```
paper-notes/{年份}-{第一作者姓}-{关键词}/
├── note.md
└── figures/          # 论文原图裁剪件 + manifest.json
```

### 脚本

依赖 `PyMuPDF`；`Pillow` 可选（用于白边修剪与旋转图转正）。

```bash
# 1. 出地图：页数、章节标题、图表题注
python3 scripts/pdf_outline.py paper.pdf --out outline.json

# 2. 抽图：按题注裁剪，自动处理旋转页，写 manifest
python3 scripts/extract_figures.py paper.pdf --outdir figures --all
python3 scripts/extract_figures.py paper.pdf --outdir figures --caption "Fig. 2"

# 3. 交付门禁：六节齐全、5.1–5.5、图片存在、无占位符、指标带年份
python3 scripts/check_note.py paper-notes/xxx/note.md
```

### 设计原则

- **顺序固定**：六节顺序不可调换，跳节等于没读。
- **证据优先**：结论后面必须能指到表/图/页码；说不清就写「未报告」。
- **原图优先**：架构图必须是论文原图，禁止重绘冒充；裁歪就整页截图。
- **时效可复核**：IF 与分区会变，笔记里保留检索日期与来源。中科院分区表自 2026 年起停止更新（文献情报中心 2026-03-27 声明），2025 年 3 月升级版为最终版。
- **来源可点**：每篇笔记的 frontmatter 必须有 `url`，§1 必须有「原文链接」行，`check_note.py` 会拦。
- **IO 先行**：§4 第一行必须是「任务与 IO」一句话，模型类与非模型类都要写；说不清输入输出的论文等于没读透。
- **门禁交付**：`check_note.py` 不通过就不算完成。

### 已知限制

- 只保证个人阅读笔记的质量，不替代同行评审。
- 论文 PDF 与裁剪出的原图受原论文许可限制：`examples/example-note.md` 中的图已省略（原文为 CC BY-NC-ND），运行 skill 时从你自己的 PDF 抽取。
- 期刊指标核验需要模型能联网；离线时只能标「未核实」。

---

## License

本仓库的代码与文档以 MIT 许可发布（见 [LICENSE](LICENSE)）。论文原文及其图表版权归原作者与出版方，不在本仓库分发。

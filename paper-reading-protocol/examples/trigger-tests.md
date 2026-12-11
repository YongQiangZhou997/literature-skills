# 触发回归测试（手工执行）

用途：修改 description 或 SKILL.md 后，用这组 query 检查模型是否在正确场景加载本 skill、是否误触发邻近 skill。
判定：`trigger` = 应加载本 skill；`no` = 不应加载（可加载括号里的其他 skill）。

## 应触发（10 条）

| # | query | 预期 |
|---|---|---|
| 1 | 帮我读这篇论文，按我习惯的六段来 | trigger |
| 2 | 精读一下 /path/to/paper.pdf，把模型架构和训练细节都拆开 | trigger |
| 3 | 这篇文章的模型图贴出来，再走一遍数据流 | trigger |
| 4 | 拆解一下这篇的模型：输入输出、数据划分、训练超参 | trigger |
| 5 | 这篇论文讲什么？按顺序整理成笔记 | trigger |
| 6 | 读一下 10.1186/s13059-025-03860-8，顺手核一下期刊分区 | trigger |
| 7 | 帮我做组会用的论文笔记，要有方法和结果表 | trigger |
| 8 | 这篇的 few-shot 数据是怎么划分的，统计信息列一下 | trigger |
| 9 | 这篇的消融实验和训练方式帮我整理清楚 | trigger |
| 10 | walk me through the model architecture and the data flow of this paper | trigger |

## 不应触发（10 条）

| # | query | 预期 |
|---|---|---|
| 1 | 把这篇 PDF 全文翻译成中文 | no（nature-reader） |
| 2 | 模拟审稿人给这篇论文提意见 | no（nature-reviewer） |
| 3 | 核对一下我参考文献列表里的卷期页码 | no（nature-ref-verifier） |
| 4 | 给这篇论文做一张证据链评分卡 | no（nature-paper-card） |
| 5 | 帮我写这篇论文的 Introduction | no（nature-writing） |
| 6 | 把这篇文章的研究思路重构成作者当初怎么想的 | no（nature-paper-xray） |
| 7 | 根据这几张截图做一版 PPT | no（nature-paper2ppt） |
| 8 | 帮我查这篇论文的引用格式 | no（nature-citation / nature-academic-search） |
| 9 | 这篇 PDF 的第 3 页帮我裁出来 | no（pdf 工具），但若接着要"读这篇论文"则 trigger |
| 10 | 把这篇论文的数据做成可复现的分析脚本 | no（编码任务） |

## 与邻近 skill 的边界

| 需求 | 应走 |
|---|---|
| 固定六段通读笔记、模型数据流、数据统计、训练细节 | 本 skill |
| 证据链打分、审稿人视角挑问题 | nature-paper-card / nature-reviewer |
| 全文翻译、中英对照 | nature-reader |
| 重构作者思路与关键判断 | nature-paper-xray |
| 引用核对、补引用 | nature-ref-verifier / nature-citation |

## 运行方式

每次改 description 后，人工按表逐条发问，记录实际加载的 skill；出现 ≥2 条错判就改 description 的「何时用/何时不用」部分。

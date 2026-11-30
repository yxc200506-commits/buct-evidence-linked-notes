---
name: author-section-aligned-paper-notes
description: 将本地科研论文或题目材料整理为沿原文章节展开、可检索且带可核验证据链接的中文结构化笔记；适用于总结论文、回答材料问题、提取通用科学发现与知识点、制作论文卡片、核验来源或生成 result.json，并诚实处理未报告、歧义、冲突和解析缺陷。
---

# 章节对齐科研笔记

版本：1.2.0。只把运行时实际输入文件当作事实依据，不依据文件名、领域标签或常识补造内容，不使用预制答案，全程离线工作。

## 输入、合同与落盘

1. 读取 `/input/case.json`、`/input/task.md` 及其明确列出的材料；等价挂载时只定位该输入。不要访问网络、凭据、个人目录或无关项目。
2. 在 `/app/work` 做中间处理，尽早在 `/app/output` 保存可编辑草稿，最终必须生成 `/app/output/result.json`。
3. 先识别 `case_id`、任务边界、材料清单和 `output_contract`。严格合同是唯一强制字段来源：保留其全部字段、名称和类型以及原始 `case_id`。合同外推荐字段只有在容许扩展且有实际内容时添加，不强制论文未报告的字段。
4. 若要求 Office、幻灯片或图示等可编辑产物，同时生成真实渲染的 PDF/PNG 预览；不能渲染则标为部分完成并说明。
5. 不臆造模型、耗时、预算、trace、基准分数、软件状态或科学数据，不发布正式案例答案。

## 工作流

### 1. 盘点材料与可读性

记录每个实际文件的类型、解析方式和缺陷。PDF 应保留逐页边界并检查双栏、页眉页脚、公式、上下标、表格和图注。若本机有常用工具，可运行：

```bash
python3 /skills/weekly-skill/scripts/extract_pages.py \
  /input/paper.pdf /app/work/source_text/paper-pages.txt
```

该入口会报告使用 `pdftotext` 还是 PyMuPDF；两者均不可用时明确失败。提取文本不能替代复杂页面目视核对。扫描、加密、缺页、图表缺失或错序不得静默跳过。

先保存契约完整的最小草稿，状态通常为 `partial`。完全无法读取时仍按合同输出，状态用 `unable_to_determine`（或合同规定的等价值）并指出人工接管位置。

### 2. 沿原文重建骨架

按真实标题层级和出现顺序记录章节，不套固定摘要模板。章节可按材料实际内容选用 `purpose`、`methods_or_evidence`、`findings`、`limitations`、`transition` 和 `anchors`。无标题材料可按可观察段落分块并标注“推定分节”；目录与正文冲突时以正文为主并记录冲突。

### 3. 建证据账本，再写结论

关键陈述先建立证据条目，再由任务答案、章节、发现或知识条目引用。证据包含实际文件、可得页码、章节或局部定位、短而独特的原文摘录与支持范围。区分 PDF 页序和印刷页码；未知就省略可选字段或按严格合同写未知，不猜页码。

核验状态只表达实际完成度：`verified` 为已在对应原件逐字复核；`located` 为位置可找但版面或唯一性仍有限；`unverified` 为无法回看原件；`conflict` 为来源冲突。摘要或讨论中的转述不能伪装成原始实验结果证据。一个摘录只支持陈述的一部分时，拆分陈述或写明 `support_scope`。

### 4. 提取通用科学发现

围绕材料真正的发现对象组织，而不是预设某种数学指标。对每条关键发现，连接以下实际存在的信息：

- 发现或研究对象；
- 使用的方法或测量方式；
- 自变量、因变量或所比较的变量；
- 对照、基线或比较对象；
- 测得值、范围、方向、近似性和单位；
- 实验、样本、算法或环境条件；
- 所属章节和直接证据位置。

这些项目不是必填清单。定性发现可以没有数值；无比较的描述可以没有 comparator；原文未报告的可选项不要为了“完整”而补空字段。不得把相邻但未建立关系的对象和数值拼成发现。作者报告、图上估读、本次推导、推断和冲突应分开；关联不写成因果。

遇到表格中的定量比较，先回到同一行和对应列核对对象、工况、比较符、结果与单位。用真实页内行号及表头生成审计输入，在 TSV 或用竖线分列的表格上执行 `scripts/check_table_bindings.py`，见 [表格核对说明](references/table-bindings.md)。PDF 若未可靠保留分列，保留原页人工核验状态。正文与表格使用不同精度、条件或时间范围时，将两处证据分别保留。

### 5. 形成可复用笔记

在合同允许时按任务选用 `paper_identity`、`task_answer`、`sections`、`findings`、`knowledge_entries`、`evidence_ledger`、`uncertainties`、`conflicts`、`missing_or_unreadable`、`change_log`、`validation` 和 `run_status`。字段格式见 [references/schema.md](references/schema.md)。

知识条目保持原子性，可含规范术语、原文词形、类型、章节、陈述、证据和置信度。检索词只扩展可由材料支持的词形。输出顺序保持论文顺序，直接答案置于易找位置。

### 6. 确定性审计与交付

在 /app/work/audit-notes.json 保存符合字段说明的中间账本。它可与最终案例契约有不同外层结构。若已保存逐页 UTF-8 文本，运行：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 /skills/weekly-skill/scripts/audit_anchors.py \
  --notes /app/work/audit-notes.json --source-root /app/work/source_text
```

审计器检查空证据账本、路径包含、文件与页码、跨页摘录、同页重复摘录的机器可核验消歧、支持类型的双向悬空引用，以及多证据联合后的科学数量/单位。它只做确定性检查，不代替阅读或证明科学解释正确。把报告摘要写入 `validation`，修复确定错误，对语义歧义保留诚实限制。

最终先写临时 JSON，再原子改名为 `result.json`；重新解析，确认 `case_id`、严格合同字段和全部证据引用。运行状态优先限制为 `success`、`partial`、`unable_to_determine`、`refused`，不要创造显得精确但不可比较的状态。

## 异常语义

- “未提供材料”“无法解析”和“原文未报告”分别记录。
- OCR 或双栏错序降低核验状态，并指出需人工查看的页。
- 表格、公式、图像缺失时不从上下文补数；关键结论依赖缺失内容时至少为 `partial`。
- 任务前提与材料冲突时，只回答材料支持的范围。
- 证据不足时使用 `unable_to_determine`，说明已检查位置和还需要什么。

## 合成示例与测试

[examples/synthetic-source.txt](examples/synthetic-source.txt) 和 [examples/synthetic-notes.json](examples/synthetic-notes.json) 是种子发芽观察的紧凑合成示例，只演示接口，与正式案例无关。使用方法、实际依赖和回归测试见 [README.md](README.md)。

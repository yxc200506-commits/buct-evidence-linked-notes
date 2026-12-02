# 章节对齐科研笔记 Skill

版本：**1.4.0**

本 Skill 将科研材料整理成沿原文结构展开、带原文证据回链的简洁笔记。核心是通用发现记录：研究对象、方法、变量、比较对象、测量值、单位、成立条件和原文位置按材料实际内容连接；材料未报告的可选项不强行补齐。

## 依赖

- 必需：Python 3.9 或更高版本；审计器只使用 Python 标准库。
- 可选 PDF 文本提取（均非必需依赖）：Poppler 的 `pdftotext`、PyMuPDF（导入名 `fitz`），或 `pypdf`。脚本按此前顺序尝试，`pypdf` 是最终回退；三者都没有时明确失败。安装纯 Python 回退可使用 `python3 -m pip install pypdf`，但标准库回归测试不要求安装它。
- Skill 本身不需要网络服务。

## 使用

运行时先按 `SKILL.md` 读取案例契约和实际材料。在具有 PDF 时，可透明选择本机已有工具提取逐页文本：

```bash
python3 scripts/extract_pages.py paper.pdf source_text/paper-pages.txt
```

脚本打印实际后端、物理页数以及 `verification=unverified`。输出用换页符分隔页面，空白页也保留一个页面槽，因而后续页码不前移。成功提取文字返回 0；PDF 可打开但所有页均无可见文本时仍原样保存页面槽、报告 `status=no_extractable_text` 并返回 1，通常表示扫描件、纯图像页或不可提取文字；所有后端失败返回 2 且不留下旧输出或半写文件。任何提取文本都不能自行标为 `verified`，也不能替代对复杂版面、图表和公式的目视检查。

审计结构化笔记：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/audit_anchors.py \
  --notes examples/synthetic-notes.json --source-root examples
```

运行回归测试：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

合成示例仅展示接口，主题为无害的电阻测量，与正式案例无关。它展示正文与表格精度不一致时分别保留，以及单一电阻测量不能识别接触变化机制。审计脚本是可选工具；报告只给出确定性错误和有限警告，不把通过审计等同于答案完整或科学结论正确。

同一物理页有正文复述、相邻图或多个面板时，可在原证据条目中加入可选 `region_proof`，用页面内唯一的原文起止短引限定正文或图注区域；旧账本无需改动。详见 [字段与核验规范](references/schema.md)。

## 表格中的条件与结果

当同一张表有多个对象、条件和量值时，可逐个检查指定页内行与列，识别数值串行、错列、比较符变化和单位变化。用法与示例见 [表格核对说明](references/table-bindings.md)。版面解析不能可靠分列时，工具会标记需要复核。

## 输出与失败语义

最终 `result.json` 优先服从输入的严格 `output_contract`，不擅自要求契约外字段。可扩展时，建议放入 `sections`、`findings`、`knowledge_entries` 与 `evidence_ledger`。状态限于 `success`、`partial`、`unable_to_determine`、`refused`；缺材料、解析失败与原文未报告须分别说明。

## 真实论文对照

在新留出的 7 页氧化锌论文上，基础组完成 11/12 项，1.3.0 完成 12/12 项；差异在于是否精确定位到子图。第一轮也记录过覆盖率下降。[本地评测与局限](references/local-evaluation.md)说明各轮版本、证据与用量。

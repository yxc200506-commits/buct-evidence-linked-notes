# 章节对齐科研笔记 Skill

版本：**1.2.0**

本 Skill 将科研材料整理成沿原文结构展开、带原文证据回链的简洁笔记。核心是通用发现记录：研究对象、方法、变量、比较对象、测量值、单位、成立条件和原文位置按材料实际内容连接；材料未报告的可选项不强行补齐。

## 依赖

- 必需：Python 3.9 或更高版本；审计器只使用 Python 标准库。
- 可选 PDF 文本提取：Poppler 的 `pdftotext`，或 PyMuPDF（导入名 `fitz`）。二者都没有时，脚本明确失败，不伪造提取结果。
- Skill 本身不需要网络服务。

## 使用

运行时先按 `SKILL.md` 读取案例契约和实际材料。在具有 PDF 时，可透明选择本机已有工具提取逐页文本：

```bash
python3 scripts/extract_pages.py paper.pdf source_text/paper-pages.txt
```

脚本优先使用 `pdftotext -layout`，不可用时尝试 PyMuPDF，并打印实际采用的后端。输出用换页符分隔页面，可供审计器核验页码。文本提取不能替代对复杂版面、图表和公式的目视检查。

审计结构化笔记：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 scripts/audit_anchors.py \
  --notes examples/synthetic-notes.json --source-root examples
```

运行回归测试：

```bash
PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v
```

合成示例仅展示接口，主题为种子发芽观察，与正式案例无关。审计报告只给出确定性错误和有限警告，不把通过审计等同于科学结论正确。

## 表格中的条件与结果

当同一张表有多个对象、条件和量值时，可逐个检查指定页内行与列，识别数值串行、错列、比较符变化和单位变化。用法与示例见 [表格核对说明](references/table-bindings.md)。版面解析不能可靠分列时，工具会标记需要复核。

## 输出与失败语义

最终 `result.json` 优先服从输入的严格 `output_contract`，不擅自要求契约外字段。可扩展时，建议放入 `sections`、`findings`、`knowledge_entries` 与 `evidence_ledger`。状态限于 `success`、`partial`、`unable_to_determine`、`refused`；缺材料、解析失败与原文未报告须分别说明。

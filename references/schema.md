# 字段与核验规范（1.4.0）

运行时 `output_contract` 是唯一强制合同。以下是合同允许扩展时的推荐结构，不得因为某字段在材料中不存在而强制补空值；只有严格合同要求的缺失字段才必须保留并按合同表达未知。

## 通用发现

发现条目以 `finding_id` 和 `statement` 为最小核心。其余字段按原文实际报告选择：

```json
{
  "finding_id": "finding-001",
  "statement": "样件 A 加载后的电阻约为 12.3 Ω，高于加载前的 10.0 Ω。",
  "object": "样件 A（加载后）",
  "method": "两端电阻测量",
  "variables": ["加载状态", "电阻"],
  "comparator": "样件 A（加载前）",
  "measured_values": [{"value": 12.3, "unit": "Ω", "variable": "电阻"}],
  "conditions": ["室温"],
  "section_id": "sec-results",
  "evidence_ids": ["ev-001"]
}
```

对象、方法、变量、比较对象、数值、单位和条件必须连到同一个发现语义中，不能把附近但无关系的量拼接。没有测量值的定性发现是合法的；单位只在原文给出或能无歧义判断时记录。

## 证据条目

```json
{
  "evidence_id": "ev-001",
  "source_file": "paper-pages.txt",
  "pdf_page": 7,
  "printed_page": "531",
  "section_id": "sec-results",
  "locator": {"label": "结果第 2 段", "occurrence": 1},
  "quote": "短而足以核验的原文摘录",
  "supports": [{"type": "finding", "id": "finding-001"}],
  "support_scope": "支持比较方向和测量值，不支持因果性",
  "verification": "verified"
}
```

逐页文本以换页符 `\f` 分页，`pdf_page` 从 1 开始。跨页拼成的摘录不是单页锚点。相同摘录在同一页重复时，字符串式“某段”不足以机器消歧；提供可验证的 `locator.occurrence`，或缩短/扩展摘录使其唯一。`supports` 可指向 `claim`、`answer`、`section`、`knowledge` 或 `finding`。记录侧也应通过 `evidence_ids`（章节用 `anchors`）回链。

同页存在正文复述、相邻图或多个子图时，可在原证据条目中加入可选区域证明，不改变交付合同：

```json
"region_proof": {
  "kind": "figure",
  "figure_label": "Figure 2",
  "panel_label": "(b)",
  "start_quote": "Figure 2. Multi-line caption first line second line (a)",
  "end_quote": "end of the Figure 2 caption"
}
```

`start_quote`、`end_quote` 必须来自指定物理页且各只出现一次；引文必须在两者之间恰好一次。`kind=figure` 时图号必须完整匹配并在来源独立行/段起点，且目标引文处的当前图号、最近面板仍分别等于 `figure_label`、`panel_label`。正文中的“见 Figure X”、`Fig 1` 对 `Figure 10`、跨过下一图/章节的宽边界均不能验证。`kind=body` 的引文不得落入边界之间可识别的图注。空白和换行会归一，因此支持多行图注；若 PDF 线性化融合页眉、面板或图文次序无法可靠识别，应转人工查看原页。任何匹配失败、重复或边界次序不明都使区域证明失败；纯自填标签不能替代来源边界。无 `region_proof` 的旧账本继续按页级规则工作。

## 章节与知识条目

章节沿原文标题和顺序记录，可按任务选择 `purpose`、`methods_or_evidence`、`findings`、`limitations`、`transition`，不强制论文未出现的内容。知识条目用 `entry_id`、`type`、`statement`、`section_id`、`evidence_ids`；同义词和检索词仅在确有用处时添加。

## 审计边界

审计器检查空证据、路径越界、文件缺失、页码、跨页摘录、重复摘录消歧、各支持类型的悬空引用，以及同一记录全部证据的数量与单位并集。科学 SI 表达（如 `5 × 10−3 mol L−1`、`20 °C`、`2.0 mg`）可被识别。数量警告只归属到具体记录，不宣称语义错误；审计通过也不证明解释正确。

## 最终检查

1. 用户每个明示问题和论文各主要结果均进入待回答清单，并已在完整初答中回答或明确标为未报告/无法判断。
2. 结构和顺序来自材料；每组比较就地连接对象、比较组、值、单位、限定词、方法/工况和位置中实际存在的部分。
3. 观察、作者解释与独立证据/测量局限分开；正文、图注、表格的不同精度或呈现不合并。
4. 任务答案、发现、章节和知识条目的证据引用均可解析；需要两处材料的主张就地列出两处来源。
5. 状态只使用 `success`、`partial`、`unable_to_determine`、`refused`；未报告、材料缺失与解析失败分别说明。
6. `result.json` 保留原 `case_id` 和严格合同全部字段，只含任务需要的通用资源，不制造分数、运行信息或科学数据。

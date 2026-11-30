# 字段与核验规范（1.1.0）

运行时 `output_contract` 是唯一强制合同。以下是合同允许扩展时的推荐结构，不得因为某字段在材料中不存在而强制补空值；只有严格合同要求的缺失字段才必须保留并按合同表达未知。

## 通用发现

发现条目以 `finding_id` 和 `statement` 为最小核心。其余字段按原文实际报告选择：

```json
{
  "finding_id": "finding-001",
  "statement": "处理组在第 7 天的发芽率高于对照组。",
  "object": "某植物种子",
  "method": "恒温培养后的计数",
  "variables": ["培养温度", "第 7 天发芽率"],
  "comparator": "25 °C 对照组",
  "measured_values": [{"value": 72, "unit": "%", "variable": "发芽率"}],
  "conditions": ["培养 7 天"],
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

## 章节与知识条目

章节沿原文标题和顺序记录，可按任务选择 `purpose`、`methods_or_evidence`、`findings`、`limitations`、`transition`，不强制论文未出现的内容。知识条目用 `entry_id`、`type`、`statement`、`section_id`、`evidence_ids`；同义词和检索词仅在确有用处时添加。

## 审计边界

审计器检查空证据、路径越界、文件缺失、页码、跨页摘录、重复摘录消歧、各支持类型的悬空引用，以及同一记录全部证据的数量与单位并集。科学 SI 表达（如 `5 × 10−3 mol L−1`、`20 °C`、`2.0 mg`）可被识别。数量警告只归属到具体记录，不宣称语义错误；审计通过也不证明解释正确。

## 最终检查

1. 结构和顺序来自材料；关键发现连接对象、方法、变量、比较、值、单位、条件和位置中实际存在的部分。
2. 任务答案、发现、章节和知识条目的证据引用均可解析；证据反向支持也不悬空。
3. 页码与摘录在同一页命中；重复摘录有真实消歧；路径不能逃出文本根目录。
4. 多条证据共同支持一个数量陈述时按并集核验；近似、推导、冲突和未报告不混写。
5. 状态只使用 `success`、`partial`、`unable_to_determine`、`refused`，并说明限制与人工接管点。
6. `result.json` 保留原 `case_id` 和严格合同全部字段；不制造分数、运行信息或科学数据。

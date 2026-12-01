# OntologyFieldMapping

本体**字段映射对照表**（审核用）。用表格表达：

`原始字段 → 业务名称 → 所属概念 → 语义定义`

适合宽表批量核对；**不是**一张字段一张大卡片。

## 快速使用

```tsx
"use client";

import {
  OntologyFieldMapping,
  demoConcepts,
  demoRows,
} from "@/components/ontology-field-mapping";

export function Demo() {
  return (
    <OntologyFieldMapping rows={demoRows} concepts={demoConcepts} />
  );
}
```

预览：`/ontology-field-mapping`

## Props

| Prop | 说明 |
|------|------|
| `rows` | 映射行（字段 + 业务名 + 概念 + 定义 + 状态） |
| `concepts` | 所属概念下拉选项 |
| `value` / `onChange` | 受控编辑 |
| `onConfirmPending` | 批量确认回调 |
| `readOnly` | 只读对照 |

## 边界

| 进库 | 不进库 |
|------|--------|
| 对照表布局与行内编辑 | 生成任务 / 保存 API |
| 勾选全选与批量确认/拒绝/待审 | 图谱 / 看板 |

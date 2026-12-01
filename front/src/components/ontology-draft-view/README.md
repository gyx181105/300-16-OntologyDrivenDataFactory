# OntologyDraftView

本体**草案视图**显示组件：实体看板 / 本体图谱 / 字段映射 / 规则（同级页签）。

- **有**：属性折叠看板、跨实体关系图谱（复用 `KnowledgeGraph`）、字段映射表、规则列表、点击筛选联动  
- **无**：生成任务、轮询、API、审核写回

## 依赖

需与本库的 [`KnowledgeGraph`](../knowledge-graph/README.md) 并列放置，并安装其依赖（sigma / graphology 等）。

## 快速使用

```tsx
import {
  OntologyDraftView,
  demoDraft,
  demoFields,
} from "@/components/ontology-draft-view";

export function Demo() {
  return <OntologyDraftView draft={demoDraft} fields={demoFields} />;
}
```

预览页：`/ontology-draft-view`

## Props

| Prop | 说明 |
|------|------|
| `draft` | `concepts` / `mappings` / `relations` / `rules` |
| `fields?` | 字段名、类型、examples（映射表展示） |
| `defaultTab?` | `board` \| `graph` \| `mappings` \| `rules` |
| `selectedConceptIds?` / `onSelectConcepts?` | 受控选中 |
| `tab?` / `onTabChange?` | 受控页签 |

## 边界

| 进库 | 不进库 |
|------|--------|
| 草案结构可视化与筛选 | 整表生成 job / 持久化 |
| 属性边折叠启发式 | 业务审核写库 |

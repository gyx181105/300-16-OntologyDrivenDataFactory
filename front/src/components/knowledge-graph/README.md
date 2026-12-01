# KnowledgeGraph

知识图谱 **显示组件**（对齐 KEE `/graph` 画布）。

- **有**：世界网格、节点/边、悬停/选中压暗、左下紧凑工具塔、点击节点后的右侧关系侧栏（Names / Relations）
- **无**：底部时间轴 / 播放岛（Yr·Mo·Dy / All time / Now）

业务取景、检索栏、实体侧栏留在调用方。

## 安装

```bash
npm install sigma graphology graphology-layout graphology-layout-forceatlas2 \
  @sigma/edge-curve @sigma/node-border @sigma/node-square lucide-react
```

## 快速使用

```tsx
"use client";

import dynamic from "next/dynamic";
import { demoNodes, demoEdges } from "@/components/knowledge-graph/demo-data";

const KnowledgeGraph = dynamic(
  () =>
    import("@/components/knowledge-graph/KnowledgeGraph").then(
      (m) => m.KnowledgeGraph,
    ),
  { ssr: false },
);

export function Demo() {
  return (
    // 父级必须有明确高度；组件根节点 absolute 铺满
    <div style={{ position: "relative", height: "100vh" }}>
      <KnowledgeGraph nodes={demoNodes} edges={demoEdges} />
    </div>
  );
}
```

预览：`/knowledge-graph`

## Props

| Prop | 说明 |
|------|------|
| `nodes` | `KgNode[]` |
| `edges` | `KgEdge[]` |
| `selectedId?` | 受控选中；不传则内部自管 |
| `onSelect?` | `(id \| null) => void` |
| `loading?` | 中间转圈 |
| `defaultLayout?` | `force` \| `circular` \| `pack`，默认 `force` |
| `className?` | 根节点 `.kg` |

### 最小字段

```ts
interface KgNode {
  id: string;
  name: string;
  color: string;
  type_key?: string | null;
  type_label?: string | null;
  shape?: "circle" | "square";
  degree?: number;
}

interface KgEdge {
  id: string;
  source: string;
  target: string;
  label?: string | null;
  derived?: boolean;
  inferred?: boolean;
  contested?: boolean;
}
```

## 左下工具塔

与 KEE 同款紧凑尺寸（约 31×31 图标格，悬停整组展开文字）：

1. **推导边**（仅当存在 `derived: true` 的边）  
2. **布局**：力导向 / 圆环 / 按类型  
3. **相机**：放大 / 缩小 / 归位  

## 节点关系侧栏

点击节点后右侧停靠面板：标题 + 类型/facts 数、Relations / History 切换、Names（多名时）、From / To 关系列表。  
关系从传入的 `edges` 就地推导；History 为占位（业务项目可自行替换数据源）。

侧栏节点可带：

```ts
{
  disambiguator: "归档状态",
  names: [{ name: "别名", sources: 3 }],
}
edges: [{ ..., as_of: "2017-02-15" }]
```

## 边界

| 进库 | 不进库 |
|------|--------|
| Sigma 画布与视觉 | 时间轴 / 播放 |
| 布局与缩放塔 | 顶栏 Search / Untyped |
| 选中/悬停交互 | API、侧栏检查器 |

源码对照：KEE `Graph.tsx` + `graphCanvas` + `graphVisuals`（去掉 scrubber）。

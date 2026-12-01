# QualityReport

八维数据质量评估报告（底座公用）。清洗 / 汇聚 / 标准化等场景通过 props 注入对象清单与检测结果即可复用。

## 预览

http://localhost:3000/quality-report

## 用法

```tsx
import { QualityReport } from "@/components/quality-report";

<QualityReport
  subjects={[{ id: "dwd_lab_result", label: "检验结果 · dwd_lab_result", group: "业务明细" }]}
  subjectId={id}
  onSelectSubject={setId}
  reportTitle="清洗质量评估"
  baselineScope="clean"
  declaredTests={tests}
  failures={failures}
  taskStatus={status}
  batchSteps={steps}
/>
```

## 依赖

- `@/components/ui`（Empty 兼容入口）
- `@/components/ui/button`、`status`、`chart`
- `@/lib/format`（`fmtNum`）
- `@/lib/utils`（`cn`）
- 主题令牌：`styles/ui-foundation.css`（挂在 `:root` / `.dark`）

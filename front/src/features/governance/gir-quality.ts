import type {
  QualityBatchStep,
  QualityDeclaredTest,
  QualityFailure,
  QualityReportSubject,
} from "@/components/quality-report"
import type { RulePack } from "@/features/rule-catalog/types"

type GirNode = {
  node_id: string
  operator: { kind: string; field_id: string }
}

type GirQualityRule = {
  node_id: string
  failed_rows: number
  failure_ratio: number | null
}

const OP_TYPE: Record<string, string> = {
  NORMALIZE: "other",
  CAST: "accepted_values",
  VALIDATE: "not_null",
  UNIQUE: "unique",
  ACCEPTED_VALUES: "accepted_values",
  MASK: "other",
}

const OP_TITLE: Record<string, string> = {
  NORMALIZE: "去空格",
  CAST: "类型转换",
  VALIDATE: "必填校验",
  UNIQUE: "唯一性",
  ACCEPTED_VALUES: "取值白名单",
  MASK: "遮盖",
}

export function girSubject(
  datasetId: string,
  datasetLabel?: string,
): QualityReportSubject {
  return {
    id: datasetId,
    label: datasetLabel || `治理产物 · ${datasetId.slice(0, 8)}`,
    group: "治理生产",
  }
}

/** 规则包中声明的质量维度检测（覆盖八维） */
export function packDeclaredTests(pack: RulePack | null | undefined): QualityDeclaredTest[] {
  if (!pack) return []
  return pack.items
    .filter((item) => item.quality)
    .map((item) => ({
      name: `pack_${item.quality!.dim}_${item.id}`,
      type: item.quality!.test_type,
      column: item.target.value === "*" ? null : item.target.value,
    }))
}

export function mergeDeclaredTests(
  ...lists: QualityDeclaredTest[][]
): QualityDeclaredTest[] {
  const seen = new Set<string>()
  const out: QualityDeclaredTest[] = []
  for (const list of lists) {
    for (const t of list) {
      const key = `${t.type}::${t.column ?? ""}::${t.name}`
      if (seen.has(key)) continue
      seen.add(key)
      out.push(t)
    }
  }
  return out
}

/** 把 GIR 算子节点映射为质量检测声明 */
export function girDeclaredTests(
  nodes: GirNode[],
  columns: Record<string, string>,
): QualityDeclaredTest[] {
  return nodes.map((n) => {
    const kind = n.operator.kind.toUpperCase()
    const column = columns[n.operator.field_id] ?? n.operator.field_id
    return {
      name: `${kind.toLowerCase()}_${column}`,
      type: OP_TYPE[kind] ?? "other",
      column,
    }
  })
}

/** 失败行 > 0 的算子记为 failures */
export function girFailures(
  nodes: GirNode[],
  columns: Record<string, string>,
  rules: GirQualityRule[],
): QualityFailure[] {
  const byId = new Map(rules.map((r) => [r.node_id, r]))
  const out: QualityFailure[] = []
  for (const n of nodes) {
    const hit = byId.get(n.node_id)
    if (!hit || hit.failed_rows <= 0) continue
    const kind = n.operator.kind.toUpperCase()
    const column = columns[n.operator.field_id] ?? n.operator.field_id
    const title = OP_TITLE[kind] ?? kind
    out.push({
      testName: `${kind.toLowerCase()}_${column}`,
      failCount: hit.failed_rows,
      human: `${column} · ${title} 未通过（${hit.failed_rows} 行）`,
    })
  }
  return out
}

export function girBatchSteps(input: {
  totalRows: number
  passedRows: number
  rejectedRows: number
  stepCount: number
}): QualityBatchStep[] {
  return [
    {
      name: "准备映射",
      state: "success",
      seconds: null,
      summary: "字段映射已就绪",
    },
    {
      name: "编译计划",
      state: "success",
      seconds: null,
      summary: `${input.stepCount} 步算子`,
    },
    {
      name: "执行治理",
      state: input.rejectedRows > 0 ? "fail" : "success",
      seconds: null,
      summary: `合格 ${input.passedRows.toLocaleString("zh-CN")} / 原始 ${input.totalRows.toLocaleString("zh-CN")}`,
    },
    {
      name: "质量汇总",
      state: "success",
      seconds: null,
      summary:
        input.rejectedRows > 0
          ? `隔离 ${input.rejectedRows.toLocaleString("zh-CN")} 行`
          : "无隔离行",
    },
  ]
}

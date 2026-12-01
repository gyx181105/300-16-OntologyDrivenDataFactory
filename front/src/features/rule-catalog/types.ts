/** 治理规则包 + 规则库条目（与 GIR 编译器解耦的新入口模型）。 */

export type RuleOps = {
  normalize: "trim" | null
  cast: "integer" | "decimal" | "date" | "string" | null
  required: boolean
  unique: boolean
  /** 取值白名单；空表示不启用 */
  accepted_values: string[] | null
  redact: boolean
}

export type RuleTargetKind = "concept_label" | "concept_id" | "field_name"

export type RuleTarget = {
  kind: RuleTargetKind
  /** 概念名 / 概念 ID / 字段名 */
  value: string
}

/** 与 QualityReport 八维对齐的质量维度 */
export type QualityDimKey =
  | "completeness"
  | "validity"
  | "uniqueness"
  | "consistency"
  | "accuracy"
  | "timeliness"
  | "referential"
  | "conformity"

export type QualityCheck = {
  dim: QualityDimKey
  /** 映射到 QualityDeclaredTest.type，用于质量报告分维 */
  test_type: string
}

/** 规则库中的一条：某个目标字段/概念如何处理 */
export type RuleItem = {
  id: string
  name: string
  target: RuleTarget
  ops: RuleOps
  /** 可选：声明所属质量维度，驱动治理质量报告八维覆盖 */
  quality?: QualityCheck
  note?: string
}

/** 治理规则列表中的一项（可复用的规则包） */
export type RulePack = {
  id: string
  name: string
  description: string
  version: string
  updated_at: string
  items: RuleItem[]
}

export const TARGET_KIND_LABEL: Record<RuleTargetKind, string> = {
  concept_label: "概念名称",
  concept_id: "概念 ID",
  field_name: "字段名",
}

export const QUALITY_DIM_LABEL: Record<QualityDimKey, string> = {
  completeness: "完整性",
  validity: "有效性",
  uniqueness: "唯一性",
  consistency: "一致性",
  accuracy: "准确性",
  timeliness: "及时性",
  referential: "关联完整性",
  conformity: "标准符合性",
}

export function emptyRuleOps(): RuleOps {
  return {
    normalize: null,
    cast: null,
    required: false,
    unique: false,
    accepted_values: null,
    redact: false,
  }
}

export function describeRuleOps(ops: RuleOps): string {
  const parts: string[] = []
  if (ops.normalize) parts.push("去空格")
  if (ops.required) parts.push("必填")
  if (ops.unique) parts.push("唯一")
  if (ops.accepted_values?.length) parts.push(`值域 ${ops.accepted_values.length}`)
  if (ops.redact) parts.push("遮盖")
  if (ops.cast) parts.push(`转 ${ops.cast}`)
  return parts.length ? parts.join(" · ") : "无处理"
}

export function describeRuleItem(item: RuleItem): string {
  const ops = describeRuleOps(item.ops)
  if (!item.quality) return ops
  const dim = QUALITY_DIM_LABEL[item.quality.dim]
  return ops === "无处理" ? `质量 · ${dim}` : `${ops} · ${dim}`
}

/** 治理规则包 + 规则库条目（与 GIR 编译器解耦的新入口模型）。 */

export type RuleOps = {
  normalize: "trim" | null
  cast: "integer" | "decimal" | "date" | "string" | null
  required: boolean
  redact: boolean
}

export type RuleTargetKind = "concept_label" | "concept_id" | "field_name"

export type RuleTarget = {
  kind: RuleTargetKind
  /** 概念名 / 概念 ID / 字段名 */
  value: string
}

/** 规则库中的一条：某个目标字段/概念如何处理 */
export type RuleItem = {
  id: string
  name: string
  target: RuleTarget
  ops: RuleOps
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

export function describeRuleOps(ops: RuleOps): string {
  const parts: string[] = []
  if (ops.normalize) parts.push("去空格")
  if (ops.required) parts.push("必填")
  if (ops.redact) parts.push("遮盖")
  if (ops.cast) parts.push(`转 ${ops.cast}`)
  return parts.length ? parts.join(" · ") : "无处理"
}

/** 治理策略：默认模板 + 概念覆盖，编译前再展开为 ConceptPolicy[]。 */

export type PolicyOps = {
  normalize: "trim" | null
  cast: "integer" | "decimal" | "date" | "string" | null
  required: boolean
  /** 仅这些 field_id 做必填；缺省且 required 时表示概念下全部字段 */
  required_fields?: string[] | null
  unique: boolean
  /** 仅这些 field_id 做 UNIQUE；缺省且 unique 时表示概念下全部字段 */
  unique_fields?: string[] | null
  /** 策略只作用于这些字段；缺省表示概念下全部绑定字段 */
  active_fields?: string[] | null
  accepted_values: string[] | null
  redact: boolean
}

export type Policy = PolicyOps & { concept_id: string }

export const DEFAULT_TEMPLATE: PolicyOps = {
  normalize: "trim",
  cast: null,
  required: false,
  required_fields: null,
  unique: false,
  unique_fields: null,
  accepted_values: null,
  redact: false,
}

export function opsKey(ops: PolicyOps): string {
  return JSON.stringify({
    normalize: ops.normalize,
    cast: ops.cast,
    required: ops.required,
    unique: ops.unique,
    unique_fields: ops.unique_fields?.length
      ? [...ops.unique_fields].sort()
      : null,
    accepted_values: ops.accepted_values,
    redact: ops.redact,
  })
}

export function isEmptyOps(ops: PolicyOps): boolean {
  return (
    !ops.normalize &&
    !ops.cast &&
    !ops.required &&
    !ops.unique &&
    !(ops.accepted_values && ops.accepted_values.length) &&
    !ops.redact
  )
}

export function sameOps(a: PolicyOps, b: PolicyOps): boolean {
  return opsKey(a) === opsKey(b)
}

export function normalizeSeedPolicy(p: {
  concept_id: string
  normalize: "trim" | "lower" | "upper" | null
  cast: "string" | "integer" | "decimal" | "date" | null
  required: boolean
  unique?: boolean
  unique_fields?: string[] | null
  accepted_values?: string[] | null
  redact: boolean
}): Policy {
  return {
    concept_id: p.concept_id,
    normalize:
      p.normalize === "lower" || p.normalize === "upper" ? "trim" : p.normalize,
    cast: p.cast,
    required: p.required,
    unique: Boolean(p.unique),
    unique_fields: p.unique_fields?.length ? [...p.unique_fields] : null,
    accepted_values: p.accepted_values?.length ? [...p.accepted_values] : null,
    redact: p.redact,
  }
}

/** 将扁平策略列表收成模板 + 覆盖。优先取出现次数最多的组合为模板。 */
export function collapsePolicies(policies: Policy[]): {
  template: PolicyOps
  conceptIds: string[]
  overrides: Record<string, PolicyOps>
} {
  if (!policies.length) {
    return { template: { ...DEFAULT_TEMPLATE }, conceptIds: [], overrides: {} }
  }
  const counts = new Map<string, { ops: PolicyOps; n: number }>()
  for (const p of policies) {
    const ops: PolicyOps = {
      normalize: p.normalize,
      cast: p.cast,
      required: p.required,
      unique: p.unique,
      unique_fields: p.unique_fields ?? null,
      accepted_values: p.accepted_values,
      redact: p.redact,
    }
    const key = opsKey(ops)
    const prev = counts.get(key)
    counts.set(key, { ops, n: (prev?.n ?? 0) + 1 })
  }
  let template = { ...DEFAULT_TEMPLATE }
  let best = 0
  for (const { ops, n } of counts.values()) {
    if (n > best) {
      best = n
      template = { ...ops }
    }
  }
  const overrides: Record<string, PolicyOps> = {}
  for (const p of policies) {
    const ops: PolicyOps = {
      normalize: p.normalize,
      cast: p.cast,
      required: p.required,
      unique: p.unique,
      unique_fields: p.unique_fields ?? null,
      accepted_values: p.accepted_values,
      redact: p.redact,
    }
    if (!sameOps(ops, template)) overrides[p.concept_id] = ops
  }
  return {
    template,
    conceptIds: policies.map((p) => p.concept_id),
    overrides,
  }
}

export function expandPolicies(
  conceptIds: string[],
  template: PolicyOps,
  overrides: Record<string, PolicyOps>,
): Policy[] {
  return conceptIds.map((concept_id) => {
    const ops = overrides[concept_id] ?? template
    return { concept_id, ...ops }
  })
}

export function describeOps(ops: PolicyOps): string {
  const parts: string[] = []
  if (ops.normalize) parts.push("去空格")
  if (ops.required) parts.push("必填")
  if (ops.unique) parts.push("唯一")
  if (ops.accepted_values?.length) parts.push(`值域 ${ops.accepted_values.length}`)
  if (ops.redact) parts.push("遮盖")
  if (ops.cast) parts.push(`转 ${ops.cast}`)
  return parts.length ? parts.join(" · ") : "无算子"
}

export type TemplateStep = {
  kind: string
  title: string
  detail: string
}

/** 与编译器算子顺序一致：NORMALIZE → CAST → VALIDATE → UNIQUE → ACCEPTED_VALUES → MASK */
export function templatePipeline(ops: PolicyOps): TemplateStep[] {
  const steps: TemplateStep[] = []
  if (ops.normalize) {
    steps.push({
      kind: "NORMALIZE",
      title: "去空格",
      detail: "去掉字段值首尾空白，例如「 张三 」→「张三」。",
    })
  }
  if (ops.cast) {
    const castLabel: Record<string, string> = {
      string: "文本",
      integer: "整数",
      decimal: "小数",
      date: "日期",
    }
    steps.push({
      kind: "CAST",
      title: `类型转换 → ${castLabel[ops.cast] ?? ops.cast}`,
      detail: `尝试把值转成 ${ops.cast}；转失败的行进入隔离，不进入合格产物。`,
    })
  }
  if (ops.required) {
    steps.push({
      kind: "VALIDATE",
      title: "必填校验",
      detail: "空值 / 纯空白视为不合格，该行进入隔离，不进入合格产物。",
    })
  }
  if (ops.unique) {
    steps.push({
      kind: "UNIQUE",
      title: "唯一性",
      detail: "同一字段值只保留首次出现，重复行进入隔离。",
    })
  }
  if (ops.accepted_values?.length) {
    steps.push({
      kind: "ACCEPTED_VALUES",
      title: "取值白名单",
      detail: `非空值必须属于约定集合（${ops.accepted_values.length} 项），否则隔离。`,
    })
  }
  if (ops.redact) {
    steps.push({
      kind: "MASK",
      title: "遮盖",
      detail: "合格产物中对该字段做脱敏遮盖，避免明文落盘。",
    })
  }
  return steps
}

export function templateExample(ops: PolicyOps): {
  before: string
  after: string
  note: string
} {
  if (isEmptyOps(ops)) {
    return { before: "（示例值）", after: "不变", note: "未配置任何算子。" }
  }
  let value = "  示例值  "
  const notes: string[] = []
  if (ops.normalize) {
    value = value.trim()
    notes.push("已去空格")
  }
  if (ops.cast === "integer") {
    value = "无法转整数 → 隔离"
    notes.push("类型转换失败会隔离")
  } else if (ops.cast === "decimal") {
    value = "无法转小数 → 隔离"
    notes.push("类型转换失败会隔离")
  } else if (ops.cast === "date") {
    value = "无法转日期 → 隔离"
    notes.push("类型转换失败会隔离")
  } else if (ops.cast === "string") {
    notes.push("保留为文本")
  }
  if (ops.required) {
    notes.push("若为空则整行隔离")
  }
  if (ops.unique) {
    notes.push("重复值仅保留首次")
  }
  if (ops.accepted_values?.length) {
    notes.push("不在值域则隔离")
  }
  if (ops.redact) {
    value = "******"
    notes.push("输出遮盖")
  }
  return {
    before: "「  示例值  」",
    after: `「${value}」`,
    note: notes.join("；") || "按模板处理后写入合格产物",
  }
}

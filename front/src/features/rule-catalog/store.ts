import {
  emptyRuleOps,
  type QualityDimKey,
  type RuleItem,
  type RulePack,
} from "./types"

const STORAGE_KEY = "odge.governance.rule-packs.v1"
export const STANDARD_CLEAN_PACK_ID = "pack-standard-clean"

function nowIso() {
  return new Date().toISOString()
}

function qualityItem(input: {
  id: string
  name: string
  dim: QualityDimKey
  test_type: string
  note: string
  ops?: RuleItem["ops"]
}): RuleItem {
  return {
    id: input.id,
    name: input.name,
    target: { kind: "concept_label", value: "*" },
    ops: input.ops ?? emptyRuleOps(),
    quality: { dim: input.dim, test_type: input.test_type },
    note: input.note,
  }
}

/** 清洗标准规则：覆盖质量八维 + 基础去空格/必填 */
export function standardCleanPack(): RulePack {
  return {
    id: STANDARD_CLEAN_PACK_ID,
    name: "清洗标准规则",
    description:
      "覆盖完整性、有效性、准确性、一致性、唯一性、及时性、关联完整性、标准符合性；默认去空格 + 必填。",
    version: "1.0.0",
    updated_at: nowIso(),
    items: [
      qualityItem({
        id: "ri-std-completeness",
        name: "完整性 · 必填非空",
        dim: "completeness",
        test_type: "not_null",
        ops: { normalize: "trim", cast: null, required: true, redact: false },
        note: "字段不得为空；文本去空格后校验。",
      }),
      qualityItem({
        id: "ri-std-validity",
        name: "有效性 · 取值合法",
        dim: "validity",
        test_type: "accepted_values",
        note: "取值落在约定类型与值域内。",
      }),
      qualityItem({
        id: "ri-std-accuracy",
        name: "准确性 · 业务准确",
        dim: "accuracy",
        test_type: "accuracy_check",
        note: "与业务事实、权威来源一致。",
      }),
      qualityItem({
        id: "ri-std-consistency",
        name: "一致性 · 跨字段一致",
        dim: "consistency",
        test_type: "consistency_check",
        note: "关联字段、口径、编码表达一致。",
      }),
      qualityItem({
        id: "ri-std-uniqueness",
        name: "唯一性 · 主键不重复",
        dim: "uniqueness",
        test_type: "unique",
        note: "业务主键 / 唯一键不得重复。",
      }),
      qualityItem({
        id: "ri-std-timeliness",
        name: "及时性 · 时效新鲜",
        dim: "timeliness",
        test_type: "freshness",
        note: "数据更新时间满足约定时效窗口。",
      }),
      qualityItem({
        id: "ri-std-referential",
        name: "关联完整性 · 引用有效",
        dim: "referential",
        test_type: "relationships",
        note: "外键 / 引用指向存在的主数据。",
      }),
      qualityItem({
        id: "ri-std-conformity",
        name: "标准符合性 · 编码规范",
        dim: "conformity",
        test_type: "标准符合性",
        note: "符合行业字典、编码与命名标准。",
      }),
    ],
  }
}

function seedPacks(): RulePack[] {
  const items: RuleItem[] = [
    {
      id: "ri-default-text",
      name: "文本通用清洗",
      target: { kind: "concept_label", value: "*" },
      ops: { normalize: "trim", cast: null, required: true, redact: false },
      quality: { dim: "completeness", test_type: "not_null" },
      note: "默认：去空格 + 必填。可用 * 表示匹配全部概念，具体绑定在执行时解析。",
    },
    {
      id: "ri-id-mask",
      name: "标识类遮盖",
      target: { kind: "concept_label", value: "患者编号" },
      ops: { normalize: "trim", cast: null, required: true, redact: true },
      note: "示例：敏感标识在合格产物中遮盖。",
    },
  ]
  return [
    standardCleanPack(),
    {
      id: "pack-general-clean",
      name: "通用清洗",
      description: "适合首轮治理：文本去空格、必填校验；可按概念追加遮盖等处理。",
      version: "0.1.0",
      updated_at: nowIso(),
      items,
    },
  ]
}

function ensureStandardPack(packs: RulePack[]): RulePack[] {
  if (packs.some((p) => p.id === STANDARD_CLEAN_PACK_ID)) return packs
  const next = [standardCleanPack(), ...packs]
  writeAll(next)
  return next
}

function readRaw(): RulePack[] | null {
  try {
    const text = localStorage.getItem(STORAGE_KEY)
    if (!text) return null
    const parsed = JSON.parse(text) as RulePack[]
    if (!Array.isArray(parsed)) return null
    return parsed
  } catch {
    return null
  }
}

function writeAll(packs: RulePack[]) {
  localStorage.setItem(STORAGE_KEY, JSON.stringify(packs))
}

export function listRulePacks(): RulePack[] {
  const existing = readRaw()
  if (!existing?.length) {
    const seeded = seedPacks()
    writeAll(seeded)
    return seeded
  }
  return ensureStandardPack(existing)
}

export function getRulePack(id: string): RulePack | null {
  return listRulePacks().find((p) => p.id === id) ?? null
}

export function saveRulePack(pack: RulePack): RulePack {
  const next = { ...pack, updated_at: nowIso() }
  const packs = listRulePacks()
  const index = packs.findIndex((p) => p.id === next.id)
  if (index >= 0) packs[index] = next
  else packs.unshift(next)
  writeAll(packs)
  return next
}

export function createRulePack(input: {
  name: string
  description?: string
}): RulePack {
  const pack: RulePack = {
    id: `pack-${crypto.randomUUID().slice(0, 8)}`,
    name: input.name.trim(),
    description: (input.description || "").trim(),
    version: "0.1.0",
    updated_at: nowIso(),
    items: [
      {
        id: `ri-${crypto.randomUUID().slice(0, 8)}`,
        name: "默认处理",
        target: { kind: "concept_label", value: "*" },
        ops: { normalize: "trim", cast: null, required: true, redact: false },
        quality: { dim: "completeness", test_type: "not_null" },
        note: "新建规则包的默认条目，可在规则库中修改。",
      },
    ],
  }
  return saveRulePack(pack)
}

export function deleteRulePack(id: string) {
  writeAll(listRulePacks().filter((p) => p.id !== id))
}

export function upsertRuleItem(packId: string, item: RuleItem): RulePack | null {
  const pack = getRulePack(packId)
  if (!pack) return null
  const items = [...pack.items]
  const index = items.findIndex((x) => x.id === item.id)
  if (index >= 0) items[index] = item
  else items.push(item)
  return saveRulePack({ ...pack, items })
}

export function removeRuleItem(packId: string, itemId: string): RulePack | null {
  const pack = getRulePack(packId)
  if (!pack) return null
  return saveRulePack({
    ...pack,
    items: pack.items.filter((x) => x.id !== itemId),
  })
}

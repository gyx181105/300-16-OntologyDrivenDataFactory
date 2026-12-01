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

function ruleItem(input: {
  id: string
  name: string
  target: RuleItem["target"]
  ops: RuleItem["ops"]
  dim?: QualityDimKey
  test_type?: string
  note: string
}): RuleItem {
  return {
    id: input.id,
    name: input.name,
    target: input.target,
    ops: input.ops,
    quality:
      input.dim && input.test_type
        ? { dim: input.dim, test_type: input.test_type }
        : undefined,
    note: input.note,
  }
}

const trimOnly = {
  normalize: "trim" as const,
  cast: null,
  required: false,
  unique: false,
  accepted_values: null,
  redact: false,
}

const trimRequiredUnique = {
  normalize: "trim" as const,
  cast: null,
  required: true,
  unique: true,
  accepted_values: null,
  redact: false,
}

/** 与基线 CSV 中英列名对齐的常见主键 / 性别字段 */
export const STANDARD_ID_FIELDS = [
  "patient_sn",
  "patient_id",
  "PAT_NO",
  "inpatient_no_id",
  "基线_inpatient_no_id",
  "id",
  "患者ID",
  "住院号",
  "基线_住院号",
] as const

export const STANDARD_GENDER_FIELDS = [
  "gender",
  "sex",
  "基线_gender",
  "性别",
  "基线_性别",
] as const

export const STANDARD_GENDER_VALUES = ["男", "女", "M", "F", "m", "f"] as const

/** 清洗标准规则：常见可执行配置（全表去空格；主键必填+唯一；性别值域） */
export function standardCleanPack(): RulePack {
  return {
    id: STANDARD_CLEAN_PACK_ID,
    name: "清洗标准规则",
    description:
      "常见清洗：已审核字段去空格；主键类必填+唯一；性别值域。仅作用于已确认映射的字段。",
    version: "2.2.0",
    updated_at: nowIso(),
    items: [
      ruleItem({
        id: "ri-std-all-trim",
        name: "全字段 · 去空格",
        target: { kind: "concept_label", value: "*" },
        ops: trimOnly,
        dim: "completeness",
        test_type: "not_null",
        note: "所有已映射字段只去首尾空格，不因空值整行隔离。",
      }),
      ...STANDARD_ID_FIELDS.map((field) =>
        ruleItem({
          id: `ri-std-unique-${field}`,
          name: `主键 · ${field}`,
          target: { kind: "field_name", value: field },
          ops: trimRequiredUnique,
          dim: "uniqueness",
          test_type: "unique",
          note: `字段 ${field}：去空格、必填、唯一（空/重复进隔离）。`,
        }),
      ),
      ...STANDARD_GENDER_FIELDS.map((field) =>
        ruleItem({
          id: `ri-std-gender-${field}`,
          name: `性别值域 · ${field}`,
          target: { kind: "field_name", value: field },
          ops: {
            normalize: "trim",
            cast: null,
            required: false,
            unique: false,
            accepted_values: [...STANDARD_GENDER_VALUES],
            redact: false,
          },
          dim: "validity",
          test_type: "accepted_values",
          note: `字段 ${field}：非空须为 男/女/M/F；空值放过，非法值隔离。`,
        }),
      ),
    ],
  }
}

const GENERAL_CLEAN_PACK_ID = "pack-general-clean"

function generalCleanPack(): RulePack {
  return {
    id: GENERAL_CLEAN_PACK_ID,
    name: "通用清洗",
    description:
      "只执行字段表里勾选的处理；通配 * 仅作为这些字段的默认去空格，不会扫全表。",
    version: "0.3.0",
    updated_at: nowIso(),
    items: [
      {
        id: "ri-default-text",
        name: "字段默认去空格",
        target: { kind: "concept_label", value: "*" },
        ops: {
          normalize: "trim",
          cast: null,
          required: false,
          unique: false,
          accepted_values: null,
          redact: false,
        },
        note: "仅作用于下方已配置的字段（默认去空格），不会对未勾选字段建步骤。",
      },
    ],
  }
}

function seedPacks(): RulePack[] {
  return [standardCleanPack(), generalCleanPack()]
}

function ensureBuiltinPacks(packs: RulePack[]): RulePack[] {
  let next = [...packs]
  let changed = false

  const std = standardCleanPack()
  const stdIndex = next.findIndex((p) => p.id === STANDARD_CLEAN_PACK_ID)
  if (stdIndex < 0) {
    next = [std, ...next]
    changed = true
  } else if (next[stdIndex]!.version !== std.version) {
    next[stdIndex] = std
    changed = true
  }

  const general = generalCleanPack()
  const generalIndex = next.findIndex((p) => p.id === GENERAL_CLEAN_PACK_ID)
  if (generalIndex < 0) {
    next.push(general)
    changed = true
  } else if (next[generalIndex]!.version !== general.version) {
    // 升级时保留用户已保存的字段级规则，只重置危险的概念/通配项
    const keptFields = next[generalIndex]!.items.filter(
      (i) => i.target.kind === "field_name",
    )
    next[generalIndex] = {
      ...general,
      items: [...general.items, ...keptFields],
      updated_at: nowIso(),
    }
    changed = true
  }

  if (changed) writeAll(next)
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
  return ensureBuiltinPacks(existing)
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
        ops: {
          normalize: "trim",
          cast: null,
          required: true,
          unique: false,
          accepted_values: null,
          redact: false,
        },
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

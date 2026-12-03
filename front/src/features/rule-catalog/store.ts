import { randomId } from "@/lib/utils"
import {
  type QualityDimKey,
  type RuleItem,
  type RulePack,
} from "./types"

const STORAGE_KEY = "odge.governance.rule-packs.v1"
export const STANDARD_CLEAN_PACK_ID = "pack-standard-clean"
export const GENERAL_CLEAN_PACK_ID = "pack-general-clean"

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

/** 清洗标准规则：仅含显式字段模板（主键/性别），不再全表去空格。 */
export function standardCleanPack(): RulePack {
  return {
    id: STANDARD_CLEAN_PACK_ID,
    name: "清洗标准规则",
    description:
      "示例模板：仅对规则里写出的主键/性别字段名生效；可在规则库增删改，不会扫全表。",
    version: "2.3.0",
    updated_at: nowIso(),
    items: [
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

function generalCleanPack(): RulePack {
  return {
    id: GENERAL_CLEAN_PACK_ID,
    name: "通用清洗",
    description:
      "只执行字段表里勾选的处理；需要去空格请在字段行勾选「去除首尾空白」。",
    version: "0.4.0",
    updated_at: nowIso(),
    items: [],
  }
}

function seedPacks(): RulePack[] {
  return [standardCleanPack(), generalCleanPack()]
}

function ensureBuiltinPacks(packs: RulePack[]): RulePack[] {
  let next = [...packs]
  let changed = false

  // 版本号由用户维护；内置包仅在缺失时种子化，不做整包覆盖。
  if (!next.some((p) => p.id === STANDARD_CLEAN_PACK_ID)) {
    next = [standardCleanPack(), ...next]
    changed = true
  }

  const generalIndex = next.findIndex((p) => p.id === GENERAL_CLEAN_PACK_ID)
  if (generalIndex < 0) {
    next.push(generalCleanPack())
    changed = true
  } else {
    // 一次性去掉历史通配 *，保留用户 version / 字段规则
    const cur = next[generalIndex]!
    const withoutStar = cur.items.filter(
      (i) =>
        !(i.target.kind === "concept_label" && i.target.value === "*"),
    )
    if (withoutStar.length !== cur.items.length) {
      next[generalIndex] = {
        ...cur,
        items: withoutStar,
        description:
          cur.description || generalCleanPack().description,
        updated_at: nowIso(),
      }
      changed = true
    }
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
  version?: string
}): RulePack {
  const version = (input.version || "0.1.0").trim() || "0.1.0"
  const pack: RulePack = {
    id: `pack-${randomId().replace(/-/g, "").slice(0, 8)}`,
    name: input.name.trim(),
    description: (input.description || "").trim(),
    version,
    updated_at: nowIso(),
    items: [],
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

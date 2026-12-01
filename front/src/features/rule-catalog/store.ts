import type { RuleItem, RulePack } from "./types"

const STORAGE_KEY = "odge.governance.rule-packs.v1"

function nowIso() {
  return new Date().toISOString()
}

function seedPacks(): RulePack[] {
  const items: RuleItem[] = [
    {
      id: "ri-default-text",
      name: "文本通用清洗",
      target: { kind: "concept_label", value: "*" },
      ops: { normalize: "trim", cast: null, required: true, redact: false },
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
  if (existing?.length) return existing
  const seeded = seedPacks()
  writeAll(seeded)
  return seeded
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

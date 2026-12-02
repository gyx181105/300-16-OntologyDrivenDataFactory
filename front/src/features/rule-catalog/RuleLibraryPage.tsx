import { useEffect, useMemo, useState } from "react"
import { Link, useParams } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import { apiClient } from "@/api/client"
import { getAlignment } from "@/api/ontology"
import { getRulePack, removeRuleItem, saveRulePack, upsertRuleItem } from "./store"
import {
  describeRuleOps,
  QUALITY_DIM_LABEL,
  type RuleItem,
  type RuleOps,
  type RulePack,
} from "./types"

type FieldRow = {
  field_id: string
  name: string
  physical_type: string
  concept_id?: string | null
  concept_label?: string
  business_name?: string
}

type FieldPolicy = {
  trim: boolean
  required: boolean
  unique: boolean
  acceptedValues: string
  redact: boolean
  cast: RuleOps["cast"]
}

type DraftEnvelope = {
  result?: {
    fields?: {
      field_id: string
      name: string
      physical_type: string
    }[]
    draft?: {
      concepts?: { concept_id: string; label: string }[]
      mappings?: {
        field_id: string
        concept_id: string | null
        business_name?: string
      }[]
    }
    business_names?: Record<string, string>
  }
}

function emptyPolicy(): FieldPolicy {
  return {
    trim: false,
    required: false,
    unique: false,
    acceptedValues: "",
    redact: false,
    cast: null,
  }
}

function parseAcceptedValues(text: string): string[] | null {
  const values = text
    .split(/[,，]/)
    .map((s) => s.trim())
    .filter(Boolean)
  return values.length ? values.slice(0, 64) : null
}

function opsFromPolicy(p: FieldPolicy): RuleOps {
  return {
    normalize: p.trim ? "trim" : null,
    required: p.required,
    unique: p.unique,
    accepted_values: parseAcceptedValues(p.acceptedValues),
    redact: p.redact,
    cast: p.cast,
  }
}

function policyFromOps(ops: RuleOps): FieldPolicy {
  return {
    trim: ops.normalize === "trim",
    required: ops.required,
    unique: Boolean(ops.unique),
    acceptedValues: ops.accepted_values?.join(", ") ?? "",
    redact: ops.redact,
    cast: ops.cast,
  }
}

function isActive(p: FieldPolicy) {
  return (
    p.trim ||
    p.required ||
    p.unique ||
    !!parseAcceptedValues(p.acceptedValues) ||
    p.redact ||
    !!p.cast
  )
}

function hydratePolicies(pack: RulePack, fields: FieldRow[]): Record<string, FieldPolicy> {
  const byName = new Map(fields.map((f) => [f.name, f.field_id]))
  const byId = new Map(fields.map((f) => [f.field_id, f.field_id]))
  const next: Record<string, FieldPolicy> = {}
  for (const item of pack.items) {
    let fieldId: string | undefined
    if (item.target.kind === "field_name") fieldId = byName.get(item.target.value)
    else if (item.target.kind === "concept_id") {
      fieldId = fields.find((f) => f.concept_id === item.target.value)?.field_id
    } else if (item.target.kind === "concept_label") {
      // 通配 * 已废弃，不再铺到全表
      if (item.target.value === "*") continue
      fieldId = fields.find((f) => f.concept_label === item.target.value)?.field_id
    }
    if (!fieldId && byId.has(item.target.value)) fieldId = item.target.value
    if (!fieldId) continue
    next[fieldId] = policyFromOps(item.ops)
  }
  return next
}

function buildItems(
  fields: FieldRow[],
  policies: Record<string, FieldPolicy>,
): RuleItem[] {
  return fields
    .filter((f) => policies[f.field_id] && isActive(policies[f.field_id]!))
    .map((f) => {
      const p = policies[f.field_id]!
      return {
        id: `ri-${f.field_id}`,
        name: f.business_name || f.name,
        target: { kind: "field_name" as const, value: f.name },
        ops: opsFromPolicy(p),
        note: f.concept_label
          ? `概念：${f.concept_label}`
          : f.concept_id
            ? `概念 ID：${f.concept_id}`
            : undefined,
      }
    })
}

function conceptFromNote(note?: string) {
  if (!note) return "—"
  return note.replace(/^概念( ID)?：/, "") || "—"
}

function OpsControls({
  policy,
  trimDisabled,
  onChange,
}: {
  policy: FieldPolicy
  trimDisabled?: boolean
  onChange: (patch: Partial<FieldPolicy>) => void
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
      <label className="inline-flex items-center gap-1">
        <input
          type="checkbox"
          disabled={trimDisabled}
          checked={policy.trim}
          onChange={(e) => onChange({ trim: e.target.checked })}
        />
        去除首尾空白
      </label>
      <label className="inline-flex items-center gap-1">
        <input
          type="checkbox"
          checked={policy.required}
          onChange={(e) => onChange({ required: e.target.checked })}
        />
        必填校验
      </label>
      <label className="inline-flex items-center gap-1">
        <input
          type="checkbox"
          checked={policy.unique}
          onChange={(e) => onChange({ unique: e.target.checked })}
        />
        唯一
      </label>
      <label className="inline-flex items-center gap-1">
        <input
          type="checkbox"
          checked={policy.redact}
          onChange={(e) => onChange({ redact: e.target.checked })}
        />
        遮盖
      </label>
      <label className="inline-flex items-center gap-1">
        类型
        <select
          className="rounded border bg-background p-1"
          value={policy.cast ?? ""}
          onChange={(e) =>
            onChange({
              cast: (e.target.value || null) as FieldPolicy["cast"],
            })
          }
        >
          <option value="">不转换</option>
          {["string", "integer", "decimal", "date"].map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </label>
      <label className="inline-flex items-center gap-1">
        值域
        <input
          className="w-[160px] rounded border bg-background p-1"
          placeholder="可选，如 男,女"
          value={policy.acceptedValues}
          onChange={(e) => onChange({ acceptedValues: e.target.value })}
          aria-label="接受值域，逗号分隔；留空表示不限制"
        />
        {policy.acceptedValues ? (
          <button
            type="button"
            className="text-xs text-muted-foreground underline"
            onClick={() => onChange({ acceptedValues: "" })}
          >
            清除
          </button>
        ) : null}
      </label>
    </div>
  )
}

type TableRow = {
  key: string
  fieldName: string
  fieldMeta: string
  concept: string
  policy: FieldPolicy
  trimDisabled?: boolean
  onChange: (patch: Partial<FieldPolicy>) => void
}

function RuleTable({
  rows,
  emptyText,
}: {
  rows: TableRow[]
  emptyText: string
}) {
  return (
    <div className="max-h-[520px] overflow-auto rounded border">
      <table className="w-full text-left text-sm">
        <thead className="sticky top-0 z-[1] bg-background text-xs text-muted-foreground">
          <tr className="border-b">
            <th className="p-2 font-medium">字段</th>
            <th className="p-2 font-medium">概念</th>
            <th className="p-2 font-medium">处理</th>
            <th className="p-2 font-medium">当前</th>
          </tr>
        </thead>
        <tbody>
          {rows.length === 0 && (
            <tr>
              <td colSpan={4} className="p-4 text-muted-foreground">
                {emptyText}
              </td>
            </tr>
          )}
          {rows.map((row) => (
            <tr key={row.key} className="border-t align-top">
              <td className="p-2">
                <div className="break-all font-medium">{row.fieldName}</div>
                <div className="text-xs text-muted-foreground">{row.fieldMeta}</div>
              </td>
              <td className="p-2 text-xs text-muted-foreground">{row.concept}</td>
              <td className="p-2">
                <OpsControls
                  policy={row.policy}
                  trimDisabled={row.trimDisabled}
                  onChange={row.onChange}
                />
              </td>
              <td className="p-2 text-xs text-muted-foreground">
                {isActive(row.policy)
                  ? describeRuleOps(opsFromPolicy(row.policy))
                  : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function LibraryEditor({
  packId,
  projectId,
  datasetId,
  onPackMetaChange,
}: {
  packId: string
  projectId: string
  datasetId: string
  onPackMetaChange?: () => void
}) {
  const [tick, setTick] = useState(0)
  const pack = useMemo(() => getRulePack(packId), [packId, tick])
  const [fields, setFields] = useState<FieldRow[]>([])
  const [policies, setPolicies] = useState<Record<string, FieldPolicy>>({})
  const [source, setSource] = useState<"draft" | "alignment" | null>(null)
  const [search, setSearch] = useState("")
  const [message, setMessage] = useState("")
  const [versionDraft, setVersionDraft] = useState(() => pack?.version ?? "0.1.0")
  useEffect(() => {
    if (pack) setVersionDraft(pack.version)
  }, [pack?.version, packId])

  const load = useMutation({
    mutationFn: async () => {
      const base =
        "/projects/" +
        encodeURIComponent(projectId) +
        "/datasets/" +
        encodeURIComponent(datasetId)
      try {
        const draft = (
          await apiClient.get<DraftEnvelope>(base + "/table-ontology/draft")
        ).data
        const result = draft.result
        if (result?.fields?.length) {
          const concepts = new Map(
            (result.draft?.concepts ?? []).map((c) => [c.concept_id, c.label]),
          )
          const mappings = new Map(
            (result.draft?.mappings ?? []).map((m) => [m.field_id, m]),
          )
          const rows: FieldRow[] = result.fields.map((f) => {
            const m = mappings.get(f.field_id)
            return {
              field_id: f.field_id,
              name: f.name,
              physical_type: f.physical_type,
              concept_id: m?.concept_id ?? null,
              concept_label: m?.concept_id
                ? concepts.get(m.concept_id)
                : undefined,
              business_name:
                result.business_names?.[f.field_id] || m?.business_name || "",
            }
          })
          return { rows, source: "draft" as const }
        }
      } catch (error: unknown) {
        const status =
          (error as { status?: number; response?: { status?: number } })?.status ??
          (error as { response?: { status?: number } })?.response?.status
        if (status !== 404) throw error
      }
      const alignment = await getAlignment(projectId, datasetId)
      const rows: FieldRow[] = alignment.fields
        .filter((f) => f.status === "proposed" && f.proposed_concept_id)
        .map((f) => ({
          field_id: f.field_id,
          name: f.physical_name,
          physical_type: f.physical_type,
          concept_id: f.proposed_concept_id,
          concept_label: f.proposed_concept_id ?? undefined,
        }))
      return { rows, source: "alignment" as const }
    },
    onSuccess: ({ rows, source: src }) => {
      setFields(rows)
      setSource(src)
      const current = getRulePack(packId)
      setPolicies(current ? hydratePolicies(current, rows) : {})
      setMessage(
        src === "draft"
          ? `已从整表本体草案加载 ${rows.length} 个字段`
          : `已从对齐建议加载 ${rows.length} 个有映射字段`,
      )
    },
  })

  useEffect(() => {
    setFields([])
    setPolicies({})
    setSource(null)
    setMessage("")
  }, [projectId, datasetId, packId])

  if (!pack) {
    return (
      <div className="rounded-md border p-6 space-y-3">
        <p className="text-sm text-muted-foreground">规则不存在或已删除。</p>
        <Button asChild variant="outline">
          <Link to="/rules">返回治理规则列表</Link>
        </Button>
      </div>
    )
  }

  const activeCount = Object.values(policies).filter(isActive).length
  const visible = fields.filter((f) => {
    const q = search.trim().toLowerCase()
    if (!q) return true
    return (
      f.name.toLowerCase().includes(q) ||
      (f.business_name || "").toLowerCase().includes(q) ||
      (f.concept_label || "").toLowerCase().includes(q)
    )
  })

  const setField = (fieldId: string, patch: Partial<FieldPolicy>) => {
    setPolicies((old) => {
      const next = { ...(old[fieldId] ?? emptyPolicy()), ...patch }
      const copy = { ...old }
      if (isActive(next)) copy[fieldId] = next
      else delete copy[fieldId]
      return copy
    })
  }

  const applyDefaultToAll = () => {
    const next: Record<string, FieldPolicy> = {}
    for (const f of fields) {
      next[f.field_id] = {
        trim: f.physical_type === "string",
        required: true,
        unique: false,
        acceptedValues: "",
        redact: false,
        cast: null,
      }
    }
    setPolicies(next)
  }

  const clearAll = () => setPolicies({})

  const qualityItems = pack.items.filter((i) => i.quality)
  const fieldItemsOnly = pack.items.filter((i) => i.target.kind === "field_name")
  const conceptItems = pack.items.filter((i) => i.target.kind !== "field_name")

  const save = () => {
    const version = versionDraft.trim()
    if (!version) {
      setMessage("版本号不能为空")
      return
    }
    if (fields.length > 0 && activeCount < 1) {
      setMessage("请至少勾选一个字段后再保存")
      return
    }
    let items = pack.items
    let detail = `版本 ${version}`
    if (fields.length > 0) {
      const fieldItems = buildItems(fields, policies)
      const preserved = pack.items.filter((i) => i.target.kind !== "field_name")
      items = [...preserved, ...fieldItems]
      detail = `版本 ${version} · ${fieldItems.length} 条字段处理`
    }
    saveRulePack({ ...pack, version, items })
    setTick((n) => n + 1)
    onPackMetaChange?.()
    setMessage(`已保存：${detail}`)
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2">
        <Button asChild variant="outline" size="sm">
          <Link to="/rules">← 治理规则列表</Link>
        </Button>
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <p className="text-xs text-muted-foreground">
            本包 {pack.items.length} 条
            {fields.length > 0
              ? ` · 已勾选 ${activeCount}/${fields.length}`
              : ""}
          </p>
          <label className="flex items-center gap-2 text-sm">
            <span className="text-xs text-muted-foreground">版本</span>
            <input
              aria-label="规则包版本号"
              className="w-[110px] rounded border bg-background px-2 py-1.5 text-sm tabular-nums"
              value={versionDraft}
              maxLength={32}
              placeholder="1.0.0"
              onChange={(e) => setVersionDraft(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter") save()
              }}
            />
          </label>
          <Button
            size="sm"
            onClick={save}
            disabled={
              !versionDraft.trim() ||
              (fields.length > 0 && activeCount < 1)
            }
          >
            保存
          </Button>
        </div>
      </div>

      {conceptItems.length > 0 && (
        <section className="rounded-md border p-4 space-y-3">
          <div>
            <h2 className="font-medium">概念规则</h2>
            <p className="text-xs text-muted-foreground mt-1">
              按概念 ID / 标签匹配的规则；清洗过程只包含下方已配置字段。
            </p>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {conceptItems.map((item) => (
              <li
                key={item.id}
                className="rounded border bg-muted/20 px-3 py-2 text-sm"
              >
                <div className="font-medium">{item.name}</div>
                <div className="text-xs text-muted-foreground mt-0.5">
                  目标{" "}
                  {item.target.kind === "concept_label"
                    ? item.target.value === "*"
                      ? "全部概念 (*)"
                      : `概念「${item.target.value}」`
                    : item.target.kind === "concept_id"
                      ? `概念 ID ${item.target.value}`
                      : item.target.value}
                  {item.quality
                    ? ` · 质量维 ${QUALITY_DIM_LABEL[item.quality.dim]}`
                    : ""}
                  {item.note ? ` · ${item.note}` : ""}
                </div>
                <div className="text-xs mt-1">{describeRuleOps(item.ops)}</div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {qualityItems.length > 0 && conceptItems.every((i) => !i.quality) && (
        <section className="rounded-md border p-4 space-y-3">
          <div>
            <h2 className="font-medium">质量维度</h2>
            <p className="text-xs text-muted-foreground mt-1">
              {pack.description || "本规则包声明的质量检测维度，执行后计入质量报告。"}
            </p>
          </div>
          <ul className="grid gap-2 sm:grid-cols-2">
            {qualityItems.map((item) => (
              <li
                key={item.id}
                className="rounded border bg-muted/20 px-3 py-2 text-sm"
              >
                <div className="font-medium">
                  {item.quality
                    ? QUALITY_DIM_LABEL[item.quality.dim]
                    : item.name}
                </div>
                <div className="text-xs text-muted-foreground mt-0.5">
                  {item.name}
                  {item.note ? ` · ${item.note}` : ""}
                </div>
              </li>
            ))}
          </ul>
        </section>
      )}

      {(fields.length > 0 || load.isError || message) && (
        <section className="rounded-md border p-4 space-y-3">
          {fields.length > 0 && (
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" onClick={applyDefaultToAll}>
                全部套用：去空格+必填
              </Button>
              <Button variant="outline" onClick={clearAll}>
                清空勾选
              </Button>
              <input
                className="rounded border bg-background p-2 text-sm"
                placeholder="搜索字段 / 业务名 / 概念"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
          )}

          {load.isError && (
            <ErrorState error={load.error} onRetry={() => load.mutate()} />
          )}
          {message && (
            <p role="status" className="text-sm text-muted-foreground">
              {message}
            </p>
          )}

          {fields.length > 0 && (
            <RuleTable
              emptyText="无匹配字段"
              rows={visible.map((f) => {
                const p = policies[f.field_id] ?? emptyPolicy()
                return {
                  key: f.field_id,
                  fieldName: f.name,
                  fieldMeta: `${f.physical_type}${
                    f.business_name ? ` · ${f.business_name}` : ""
                  }`,
                  concept: f.concept_label || f.concept_id || "未映射",
                  policy: p,
                  trimDisabled: f.physical_type !== "string",
                  onChange: (patch) => setField(f.field_id, patch),
                }
              })}
            />
          )}
        </section>
      )}

      {fieldItemsOnly.length > 0 && !fields.length && (
        <section className="rounded-md border p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
            <span>
              已保存字段处理 {fieldItemsOnly.length} 条
              {conceptItems.length
                ? `（另有概念项 ${conceptItems.length} 条，见上方）`
                : ""}
            </span>
            <Button onClick={() => load.mutate()} disabled={load.isPending}>
              {load.isPending ? "加载中…" : "继续添加清洗规则"}
            </Button>
          </div>
          <RuleTable
            emptyText="暂无规则"
            rows={fieldItemsOnly.map((item) => {
              const policy = policyFromOps(item.ops)
              return {
                key: item.id,
                fieldName: item.target.value,
                fieldMeta: item.name,
                concept: conceptFromNote(item.note),
                policy,
                onChange: (patch) => {
                  const next = { ...policy, ...patch }
                  if (!isActive(next)) {
                    removeRuleItem(pack.id, item.id)
                  } else {
                    upsertRuleItem(pack.id, {
                      ...item,
                      ops: opsFromPolicy(next),
                    })
                  }
                  setTick((n) => n + 1)
                },
              }
            })}
          />
        </section>
      )}

      {!fields.length && fieldItemsOnly.length === 0 && (
        <section className="rounded-md border p-4 space-y-3">
          <p className="text-sm text-muted-foreground">
            {qualityItems.length
              ? "已包含标准质量维度。选择数据集后可继续配置字段级清洗。"
              : "暂无字段级清洗规则。选择数据集后开始配置。"}
          </p>
          <Button onClick={() => load.mutate()} disabled={load.isPending}>
            {load.isPending ? "加载中…" : "加载字段并配置清洗"}
          </Button>
        </section>
      )}
    </div>
  )
}

export function RuleLibraryPage() {
  const { packId = "" } = useParams()
  const [titleTick, setTitleTick] = useState(0)
  const pack = useMemo(
    () => getRulePack(packId),
    [packId, titleTick],
  )

  return (
    <WorkspaceLayout
      title={pack ? `规则 · ${pack.name} · v${pack.version}` : "规则库"}
    >
      {!pack ? (
        <div className="rounded-md border p-6 space-y-3">
          <p className="text-sm text-muted-foreground">规则不存在或已删除。</p>
          <Button asChild variant="outline">
            <Link to="/rules">返回治理规则列表</Link>
          </Button>
        </div>
      ) : (
        <DatasetSelector>
          {(projectId, datasetId) => (
            <LibraryEditor
              key={`${packId}:${projectId}:${datasetId}`}
              packId={packId}
              projectId={projectId}
              datasetId={datasetId}
              onPackMetaChange={() => setTitleTick((n) => n + 1)}
            />
          )}
        </DatasetSelector>
      )}
    </WorkspaceLayout>
  )
}

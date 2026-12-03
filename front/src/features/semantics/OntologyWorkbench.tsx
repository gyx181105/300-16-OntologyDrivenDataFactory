import { useEffect, useMemo, useState } from "react"
import { Button } from "@/components/ui/button"
import { randomId } from "@/lib/utils"
import { DraftGraph } from "@/components/ontology-draft-view/DraftGraph"
import { EntityBoard } from "@/components/ontology-draft-view/EntityBoard"
import {
  buildOntologyViewModel,
  fieldIdsForSelection,
} from "@/components/ontology-draft-view"
import {
  OntologyFieldMapping,
  type MappingRow,
  type TemporalPhase,
  type TemporalRole,
} from "@/components/ontology-field-mapping"

type Review = "pending" | "confirmed" | "rejected"
export type EditableMapping = {
  field_id: string
  concept_id: string | null
  business_name?: string
  description: string
  temporal_role?: TemporalRole
  phase?: TemporalPhase | null
  time_ref?: string | null
}
export type EditableDraft = {
  concepts: { concept_id: string; label: string; description: string }[]
  mappings: EditableMapping[]
  relations: { subject: string; predicate: string; object: string }[]
  rules: { concept_id: string; description: string }[]
}

function normalizeTemporal(m: EditableMapping | undefined): Pick<
  MappingRow,
  "temporal_role" | "phase" | "time_ref"
> {
  const role = m?.temporal_role ?? "none"
  if (role === "timed") {
    return {
      temporal_role: "timed",
      phase: m?.phase ?? null,
      time_ref: m?.time_ref ?? null,
    }
  }
  return {
    temporal_role: role === "anchor" ? "anchor" : "none",
    phase: role === "anchor" ? m?.phase ?? null : null,
    time_ref: null,
  }
}
export type EditPayload = {
  draft: EditableDraft
  reviews: Record<string, Review>
  business_names: Record<string, string>
}

type Field = {
  field_id: string
  name: string
  physical_type: string
  examples?: (string | number | boolean)[]
}

type Tab = "graph" | "board" | "fields" | "temporal" | "concepts" | "relations" | "rules"

type Props = {
  draft: EditableDraft
  fields: Field[]
  reviews?: Record<string, Review>
  businessNames?: Record<string, string>
  busy: boolean
  promoteBusy?: boolean
  saveError?: string
  onSave: (value: EditPayload) => void
  onPromote?: (value: EditPayload) => void
  onDirtyChange?: (dirty: boolean) => void
}

const control = "rounded border bg-background px-2 py-1 text-sm w-full"

export function OntologyWorkbench({
  draft,
  fields,
  reviews,
  businessNames,
  busy,
  promoteBusy = false,
  saveError,
  onSave,
  onPromote,
  onDirtyChange,
}: Props) {
  const [value, setValue] = useState<EditPayload>(() => ({
    draft,
    reviews: Object.fromEntries(
      fields.map((f) => [f.field_id, reviews?.[f.field_id] ?? "pending"]),
    ),
    business_names: Object.fromEntries(
      fields.map((f) => [
        f.field_id,
        businessNames?.[f.field_id] ??
          draft.mappings.find((m) => m.field_id === f.field_id)?.business_name ??
          "",
      ]),
    ),
  }))
  const baseline = useMemo(() => JSON.stringify({draft,reviews:Object.fromEntries(fields.map(f=>[f.field_id,reviews?.[f.field_id]??"pending"])),business_names:Object.fromEntries(fields.map(f=>[f.field_id,businessNames?.[f.field_id]??draft.mappings.find(m=>m.field_id===f.field_id)?.business_name??""]))}),[draft,fields,reviews,businessNames])
  const dirty = JSON.stringify(value) !== baseline
  useEffect(()=>{onDirtyChange?.(dirty)},[dirty,onDirtyChange])
  useEffect(()=>{
    if(!dirty)return
    const warn=(e:BeforeUnloadEvent)=>{e.preventDefault();e.returnValue=""}
    window.addEventListener("beforeunload",warn)
    return ()=>window.removeEventListener("beforeunload",warn)
  },[dirty])
  const [tab, setTab] = useState<Tab>("fields")
  const [error, setError] = useState("")
  const [selectedConceptIds, setSelectedConceptIds] = useState<string[]>([])

  const d = value.draft
  const model = useMemo(() => buildOntologyViewModel(d, fields), [d, fields])
  const selectedSet = useMemo(() => new Set(selectedConceptIds), [selectedConceptIds])
  const selectedFieldIds = useMemo(
    () => fieldIdsForSelection(model, selectedSet),
    [model, selectedSet],
  )

  const mappingRows: MappingRow[] = useMemo(
    () =>
      fields.map((f) => {
        const m = d.mappings.find((x) => x.field_id === f.field_id)
        return {
          field_id: f.field_id,
          name: f.name,
          physical_type: f.physical_type,
          examples: f.examples,
          business_name: value.business_names[f.field_id] ?? "",
          concept_id: m?.concept_id ?? null,
          description: m?.description ?? "",
          status: value.reviews[f.field_id] ?? "pending",
          ...normalizeTemporal(m),
        }
      }),
    [fields, d.mappings, value.business_names, value.reviews],
  )

  const mappingConcepts = useMemo(
    () => d.concepts.map((c) => ({ id: c.concept_id, label: c.label })),
    [d.concepts],
  )

  const applyMappingRows = (rows: MappingRow[]) => {
    setValue((v) => {
      const byId = new Map(rows.map((r) => [r.field_id, r]))
      const business_names = { ...v.business_names }
      const reviews = { ...v.reviews }
      const mappingById = new Map(v.draft.mappings.map((m) => [m.field_id, { ...m }]))
      for (const [id, row] of byId) {
        business_names[id] = row.business_name
        reviews[id] = row.status
        mappingById.set(id, {
          field_id: id,
          concept_id: row.concept_id,
          description: row.description,
          business_name: row.business_name,
          temporal_role: row.temporal_role,
          phase: row.phase,
          time_ref: row.time_ref,
        })
      }
      return {
        ...v,
        business_names,
        reviews,
        draft: { ...v.draft, mappings: [...mappingById.values()] },
      }
    })
  }

  // 只重新审核受概念、关系或规则变更影响的字段。
  const changeDraft = (next: EditableDraft) =>
    setValue((v) => {
      const affected = new Set<string>()
      const changed = <T,>(before: T[], after: T[], mark: (item: T) => void) => {
        const old = new Set(before.map(x => JSON.stringify(x)))
        const fresh = new Set(after.map(x => JSON.stringify(x)))
        before.filter(x => !fresh.has(JSON.stringify(x))).forEach(mark)
        after.filter(x => !old.has(JSON.stringify(x))).forEach(mark)
      }
      changed(v.draft.concepts, next.concepts, c => affected.add(c.concept_id))
      changed(v.draft.relations, next.relations, r => { affected.add(r.subject); affected.add(r.object) })
      changed(v.draft.rules, next.rules, r => affected.add(r.concept_id))
      const reviews = {...v.reviews}
      for (const m of next.mappings) if (m.concept_id && affected.has(m.concept_id)) reviews[m.field_id] = "pending"
      return {...v, draft: next, reviews}
    })
  const conceptOptions = (
    <>
      {d.concepts.map((c) => (
        <option key={c.concept_id} value={c.concept_id}>
          {c.label}
        </option>
      ))}
    </>
  )
  const confirmed = Object.values(value.reviews).filter((s) => s === "confirmed").length
  const rejected = Object.values(value.reviews).filter((s) => s === "rejected").length
  const promotable = fields.filter((f) => {
    if (value.reviews[f.field_id] !== "confirmed") return false
    const m = d.mappings.find((x) => x.field_id === f.field_id)
    return !!(
      value.business_names[f.field_id]?.trim() &&
      m?.concept_id &&
      m.description.trim()
    )
  }).length

  const selectConcepts = (ids: string[], next?: Tab) => {
    setSelectedConceptIds(ids)
    if (next) setTab(next)
  }

  const temporalFieldIds = useMemo(
    () =>
      new Set(
        mappingRows
          .filter((row) => row.temporal_role !== "none")
          .map((row) => row.field_id),
      ),
    [mappingRows],
  )

  const tabs: { id: Tab; title: string }[] = [
    { id: "graph", title: "本体图谱" },
    { id: "board", title: "实体看板" },
    { id: "fields", title: `字段映射 (${fields.length})` },
    { id: "temporal", title: `时间本体 (${temporalFieldIds.size})` },
    { id: "concepts", title: `概念 (${d.concepts.length})` },
    { id: "relations", title: `关系 (${d.relations.length})` },
    { id: "rules", title: `规则 (${d.rules.length})` },
  ]

  return (
    <section className="rounded-lg border p-4 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span>
            已确认 {confirmed} / {fields.length}
          </span>
          <span>·</span>
          <span>已拒绝 {rejected}</span>
          <span>·</span>
          <span>概念 {d.concepts.length}</span>
          <span>·</span>
          <span>关系 {d.relations.length}</span>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" disabled={busy || promoteBusy} onClick={() => onSave(value)}>
            {busy ? "保存中…" : dirty ? "保存编辑与审核（未保存）" : "保存编辑与审核"}
          </Button>
          {onPromote && (
            <Button
              type="button"
              variant="outline"
              disabled={busy || promoteBusy || promotable < 1}
              title={
                promotable < 1
                  ? "请先确认至少一个语义完整的字段映射"
                  : dirty
                    ? "将先保存当前编辑，再晋升到治理"
                    : "写入审核记录并进入 GIR"
              }
              onClick={() => onPromote(value)}
            >
              {promoteBusy ? "晋升中…" : `确认并进入治理 (${promotable})`}
            </Button>
          )}
        </div>
      </div>
      {saveError && (
        <p role="alert" className="rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {saveError}
        </p>
      )}

      <div className="flex flex-wrap gap-2">
        {tabs.map((item) => (
          <Button
            key={item.id}
            size="sm"
            variant={tab === item.id ? "default" : "outline"}
            onClick={() => {
              setTab(item.id)
              setError("")
            }}
          >
            {item.title}
          </Button>
        ))}
        {selectedConceptIds.length > 0 && (
          <Button size="sm" variant="outline" onClick={() => setSelectedConceptIds([])}>
            清除筛选
          </Button>
        )}
      </div>

      {error && (
        <p role="alert" className="text-sm text-destructive">
          {error}
        </p>
      )}

      <div className={"min-w-0 space-y-3" + (busy ? " opacity-80" : "")}>
        {tab === "graph" && (
          <DraftGraph
            model={model}
            selectedConceptIds={selectedSet}
            onSelectConcepts={(ids) => selectConcepts(ids, ids.length ? "fields" : undefined)}
          />
        )}
        {tab === "board" && (
          <EntityBoard
            model={model}
            selectedConceptIds={selectedSet}
            onSelectConcepts={(ids) => selectConcepts(ids, "fields")}
          />
        )}
        {tab === "fields" && (
          <OntologyFieldMapping
            className="ofd-embed"
            rows={mappingRows}
            value={mappingRows}
            concepts={mappingConcepts}
            fieldIds={selectedConceptIds.length ? selectedFieldIds : null}
            readOnly={busy}
            onChange={applyMappingRows}
          />
        )}
        {tab === "temporal" && (
          temporalFieldIds.size === 0 ? (
            <p className="rounded-md border px-3 py-6 text-center text-sm text-muted-foreground">
              当前没有时间相关字段。可在「字段映射」中将时间角色改为「时间锚点」或「相对时间」，或重新生成本体草案让模型补全。
            </p>
          ) : (
            <OntologyFieldMapping
              className="ofd-embed"
              rows={mappingRows}
              value={mappingRows}
              concepts={mappingConcepts}
              fieldIds={temporalFieldIds}
              readOnly={busy}
              onChange={applyMappingRows}
            />
          )
        )}
        {tab === "concepts" && (
          <>
            <Button
              variant="outline"
              onClick={() =>
                changeDraft({
                  ...d,
                  concepts: [
                    ...d.concepts,
                    {
                      concept_id: randomId(),
                      label: "新概念",
                      description: "待补充",
                    },
                  ],
                })
              }
            >
              新增概念
            </Button>
            {d.concepts.map((c, i) => (
              <div key={c.concept_id} className="space-y-2 rounded border p-2">
                <input
                  aria-label="概念名称"
                  className={control}
                  value={c.label}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      concepts: d.concepts.map((x, j) =>
                        j === i ? { ...x, label: e.target.value } : x,
                      ),
                    })
                  }
                />
                <textarea
                  aria-label="概念定义"
                  className={control}
                  value={c.description}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      concepts: d.concepts.map((x, j) =>
                        j === i ? { ...x, description: e.target.value } : x,
                      ),
                    })
                  }
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    if (
                      d.mappings.some((m) => m.concept_id === c.concept_id) ||
                      d.relations.some(
                        (r) =>
                          r.subject === c.concept_id || r.object === c.concept_id,
                      ) ||
                      d.rules.some((r) => r.concept_id === c.concept_id)
                    ) {
                      setError("该概念仍被引用，请先解除引用")
                      return
                    }
                    setError("")
                    changeDraft({
                      ...d,
                      concepts: d.concepts.filter((_, j) => j !== i),
                    })
                  }}
                >
                  删除
                </Button>
              </div>
            ))}
          </>
        )}
        {tab === "relations" && (
          <>
            <Button
              variant="outline"
              disabled={!d.concepts.length}
              onClick={() => {
                const id = d.concepts[0]?.concept_id
                if (id)
                  changeDraft({
                    ...d,
                    relations: [
                      ...d.relations,
                      { subject: id, predicate: "关联", object: id },
                    ],
                  })
              }}
            >
              新增关系
            </Button>
            {d.relations.map((r, i) => (
              <div key={i} className="grid gap-2 md:grid-cols-4">
                <select
                  aria-label="起点"
                  className={control}
                  value={r.subject}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      relations: d.relations.map((x, j) =>
                        j === i ? { ...x, subject: e.target.value } : x,
                      ),
                    })
                  }
                >
                  {conceptOptions}
                </select>
                <input
                  aria-label="关系名称"
                  className={control}
                  value={r.predicate}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      relations: d.relations.map((x, j) =>
                        j === i ? { ...x, predicate: e.target.value } : x,
                      ),
                    })
                  }
                />
                <select
                  aria-label="终点"
                  className={control}
                  value={r.object}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      relations: d.relations.map((x, j) =>
                        j === i ? { ...x, object: e.target.value } : x,
                      ),
                    })
                  }
                >
                  {conceptOptions}
                </select>
                <Button
                  variant="outline"
                  onClick={() =>
                    changeDraft({
                      ...d,
                      relations: d.relations.filter((_, j) => j !== i),
                    })
                  }
                >
                  删除
                </Button>
              </div>
            ))}
          </>
        )}
        {tab === "rules" && (
          <>
            <Button
              variant="outline"
              disabled={!d.concepts.length}
              onClick={() => {
                const id = d.concepts[0]?.concept_id
                if (id)
                  changeDraft({
                    ...d,
                    rules: [...d.rules, { concept_id: id, description: "待补充" }],
                  })
              }}
            >
              新增规则
            </Button>
            {d.rules.map((r, i) => (
              <div key={i} className="space-y-2 rounded border p-2">
                <select
                  aria-label="规则概念"
                  className={control}
                  value={r.concept_id}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      rules: d.rules.map((x, j) =>
                        j === i ? { ...x, concept_id: e.target.value } : x,
                      ),
                    })
                  }
                >
                  {conceptOptions}
                </select>
                <textarea
                  aria-label="规则定义"
                  className={control}
                  value={r.description}
                  onChange={(e) =>
                    changeDraft({
                      ...d,
                      rules: d.rules.map((x, j) =>
                        j === i ? { ...x, description: e.target.value } : x,
                      ),
                    })
                  }
                />
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() =>
                    changeDraft({
                      ...d,
                      rules: d.rules.filter((_, j) => j !== i),
                    })
                  }
                >
                  删除
                </Button>
              </div>
            ))}
          </>
        )}
      </div>
    </section>
  )
}

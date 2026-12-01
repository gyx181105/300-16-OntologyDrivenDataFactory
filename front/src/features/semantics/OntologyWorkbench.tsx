import { useEffect, useMemo, useState } from "react"
import { Button } from "@/components/ui/button"
import { DraftGraph } from "@/components/ontology-draft-view/DraftGraph"
import { EntityBoard } from "@/components/ontology-draft-view/EntityBoard"
import {
  buildOntologyViewModel,
  fieldIdsForSelection,
} from "@/components/ontology-draft-view"

type Review = "pending" | "confirmed" | "rejected"
export type EditableDraft = {
  concepts: { concept_id: string; label: string; description: string }[]
  mappings: { field_id: string; concept_id: string | null; business_name?: string; description: string }[]
  relations: { subject: string; predicate: string; object: string }[]
  rules: { concept_id: string; description: string }[]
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

type Tab = "graph" | "board" | "fields" | "concepts" | "relations" | "rules"

type Props = {
  draft: EditableDraft
  fields: Field[]
  reviews?: Record<string, Review>
  businessNames?: Record<string, string>
  busy: boolean
  onSave: (value: EditPayload) => void
  onDirtyChange?: (dirty: boolean) => void
}

const control = "rounded border bg-background px-2 py-1 text-sm w-full"

export function OntologyWorkbench({
  draft,
  fields,
  reviews,
  businessNames,
  busy,
  onSave,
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
  const [tab, setTab] = useState<Tab>("graph")
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState("all")
  const [error, setError] = useState("")
  const [selectedConceptIds, setSelectedConceptIds] = useState<string[]>([])

  const d = value.draft
  const model = useMemo(() => buildOntologyViewModel(d, fields), [d, fields])
  const selectedSet = useMemo(() => new Set(selectedConceptIds), [selectedConceptIds])
  const selectedFieldIds = useMemo(
    () => fieldIdsForSelection(model, selectedSet),
    [model, selectedSet],
  )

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
  const updateField = (
    id: string,
    patch: Partial<EditableDraft["mappings"][number]>,
    name?: string,
  ) =>
    setValue((v) => ({
      ...v,
      draft: {
        ...v.draft,
        mappings: v.draft.mappings.map((m) =>
          m.field_id === id ? { ...m, ...patch, ...(name === undefined ? {} : {business_name:name}) } : m,
        ),
      },
      business_names:
        name === undefined ? v.business_names : { ...v.business_names, [id]: name },
      reviews: { ...v.reviews, [id]: "pending" },
    }))
  const valid = (id: string) =>
    !!value.business_names[id]?.trim() &&
    d.mappings.some((m) => m.field_id === id && m.concept_id && m.description.trim())
  const visible = fields.filter(
    (f) =>
      (!selectedFieldIds || selectedFieldIds.has(f.field_id)) &&
      (filter === "all" || value.reviews[f.field_id] === filter) &&
      (f.name + " " + value.business_names[f.field_id])
        .toLowerCase()
        .includes(search.toLowerCase()),
  )
  const conceptOptions = (
    <>
      {d.concepts.map((c) => (
        <option key={c.concept_id} value={c.concept_id}>
          {c.label}
        </option>
      ))}
    </>
  )
  const review = (id: string, status: Review) =>
    setValue((v) => ({ ...v, reviews: { ...v.reviews, [id]: status } }))
  const confirmed = Object.values(value.reviews).filter((s) => s === "confirmed").length
  const rejected = Object.values(value.reviews).filter((s) => s === "rejected").length

  const selectConcepts = (ids: string[], next?: Tab) => {
    setSelectedConceptIds(ids)
    if (next) setTab(next)
  }

  const tabs: { id: Tab; title: string }[] = [
    { id: "graph", title: "本体图谱" },
    { id: "board", title: "实体看板" },
    { id: "fields", title: `字段映射 (${fields.length})` },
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
        <Button disabled={busy} onClick={() => onSave(value)}>
          {busy ? "保存中…" : dirty ? "保存编辑与审核（未保存）" : "保存编辑与审核"}
        </Button>
      </div>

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

      <fieldset disabled={busy} className="min-w-0 space-y-3">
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
          <>
            <div className="flex flex-wrap gap-2">
              <input
                className="rounded border bg-background p-2 text-sm"
                placeholder="搜索字段或业务名称"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
              <select
                className="rounded border bg-background p-2 text-sm"
                value={filter}
                onChange={(e) => setFilter(e.target.value)}
              >
                <option value="all">全部</option>
                <option value="pending">待审核</option>
                <option value="confirmed">已确认</option>
                <option value="rejected">已拒绝</option>
              </select>
              <Button
                variant="outline"
                onClick={() => {
                  if (
                    window.confirm("确认当前筛选中语义完整的待审核字段？")
                  ) {
                    setValue((v) => ({
                      ...v,
                      reviews: {
                        ...v.reviews,
                        ...Object.fromEntries(
                          visible
                            .filter(
                              (f) =>
                                valid(f.field_id) &&
                                v.reviews[f.field_id] === "pending",
                            )
                            .map((f) => [f.field_id, "confirmed" as Review]),
                        ),
                      },
                    }))
                  }
                }}
              >
                批量确认待审核
              </Button>
            </div>
            <div className="max-h-[650px] space-y-2 overflow-auto">
              {visible
                .map((f) => {
                  const m = d.mappings.find((x) => x.field_id === f.field_id)
                  return (
                    <div key={f.field_id} className="space-y-2 rounded border p-3">
                      <div className="flex justify-between text-sm">
                        <strong>
                          {f.name} · {f.physical_type}
                        </strong>
                        <span>
                          {
                            {
                              pending: "待审核",
                              confirmed: "已确认",
                              rejected: "已拒绝",
                            }[value.reviews[f.field_id] ?? "pending"]
                          }
                        </span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {f.examples?.map(String).join(" · ")}
                      </p>
                      <div className="grid gap-2 md:grid-cols-2">
                        <label className="text-xs">
                          业务名称
                          <input
                            className={control}
                            value={value.business_names[f.field_id] ?? ""}
                            onChange={(e) => updateField(f.field_id, {}, e.target.value)}
                          />
                        </label>
                        <label className="text-xs">
                          所属概念
                          <select
                            className={control}
                            value={m?.concept_id ?? ""}
                            onChange={(e) =>
                              updateField(f.field_id, {
                                concept_id: e.target.value || null,
                              })
                            }
                          >
                            <option value="">未确定</option>
                            {conceptOptions}
                          </select>
                        </label>
                      </div>
                      <label className="block text-xs">
                        语义定义
                        <textarea
                          className={control}
                          value={m?.description ?? ""}
                          onChange={(e) =>
                            updateField(f.field_id, { description: e.target.value })
                          }
                        />
                      </label>
                      <div className="flex gap-2">
                        <Button
                          size="sm"
                          disabled={!valid(f.field_id) || busy}
                          onClick={() => review(f.field_id, "confirmed")}
                        >
                          确认
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => review(f.field_id, "rejected")}
                        >
                          拒绝
                        </Button>
                        <Button
                          size="sm"
                          variant="outline"
                          onClick={() => review(f.field_id, "pending")}
                        >
                          待审核
                        </Button>
                      </div>
                    </div>
                  )
                })}
            </div>
          </>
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
                      concept_id: crypto.randomUUID(),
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
      </fieldset>
    </section>
  )
}

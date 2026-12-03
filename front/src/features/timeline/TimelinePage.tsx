import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { WorkspaceScopeSelects } from "@/components/common/WorkspaceScopeSelects"
import { TimelineStoryboard } from "./TimelineStoryboard"

type Field = {
  field_id: string
  label: string
  role: string
  phase?: string | null
  review?: string
}

function preferEntityField(fields: Field[]): string {
  const ranked = fields
    .map((f) => {
      const label = f.label || ""
      const low = label.toLowerCase()
      let score = 0
      if (/患者标识|patient_sn|patient\s*id|实体\s*id/i.test(label)) score += 20
      if (/patient_sn|patient_id|_sn$/.test(low)) score += 12
      if (/标识|编号/.test(label) || /(^|_)id$/i.test(label)) score += 6
      if (f.role === "none") score += 3
      if (f.review === "confirmed") score += 2
      return { id: f.field_id, score }
    })
    .sort((a, b) => b.score - a.score)
  if (ranked[0] && ranked[0].score > 0) return ranked[0].id
  return fields.find((f) => f.role === "none")?.field_id || fields[0]?.field_id || ""
}
type Diagnostics = {
  total_fields?: number
  usable_fields: number
  confirmed_fields?: number
  pending_fields?: number
  rejected_fields?: number
  anchor_fields: number
  timed_fields: number
  none_fields?: number
  row_count?: number
  static_fields?: number
  hint?: string
}
type Attr = { field_id: string; label: string; value: string | number | boolean }
type RecordRow = {
  field_id: string
  label: string
  kind: string
  value: string | number | boolean
  date: string | null
  anchor_date: string | null
  relative_day: number | null
  phase: string | null
  quality: string
  source_row: number
}
type Timeline = {
  entity_id: string
  origin: string | null
  anchor_ambiguous: boolean
  attributes: Attr[]
  records: RecordRow[]
  summary: {
    attribute_count: number
    event_count: number
    observation_count: number
    state_count: number
    dated_count: number
    phase_count: number
    phases: string[]
    span_days: number | null
    nonempty_temporal_values: number
  }
  diagnostics: Diagnostics
}
type Mode = "absolute" | "relative" | "phase"

const selectClass = "h-9 rounded-md border bg-background px-2 text-sm"
const PHASE_LABEL: Record<string, string> = {
  baseline: "基线",
  preoperative: "术前",
  postoperative: "术后",
  followup: "随访",
}
const MODE_LABEL: Record<Mode, string> = {
  absolute: "绝对时间",
  relative: "相对时间",
  phase: "阶段模式",
}

function phaseLabel(p: string | null | undefined) {
  if (!p) return "未标注阶段"
  return PHASE_LABEL[p] ?? p
}

function Panel({ projectId, datasetId }: { projectId: string; datasetId: string }) {
  const base =
    "/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId) +
    "/timeline"
  const [field, setField] = useState("")
  const [entity, setEntity] = useState("")
  const [anchor, setAnchor] = useState("")
  const [query, setQuery] = useState("")
  const [offset, setOffset] = useState(0)
  const [state, setState] = useState("")
  const [modeOverride, setModeOverride] = useState<Mode | null>(null)
  const listId = "timeline-entity-options"

  const config = useQuery({
    queryKey: [base, "config"],
    queryFn: async () =>
      (await apiClient.get<{ fields: Field[]; diagnostics: Diagnostics }>(base + "/config")).data,
  })
  const fields = config.data?.fields ?? []
  const cfgDiag = config.data?.diagnostics
  const fieldMeta = fields.find((f) => f.field_id === field)

  useEffect(() => {
    if (!fields.length || field) return
    setField(preferEntityField(fields))
  }, [fields, field])

  const entities = useQuery({
    queryKey: [base, "entities", field, query, offset],
    enabled: !!field,
    queryFn: async () =>
      (
        await apiClient.post<{ items: string[]; total: number }>(base + "/entities", {
          entity_field: field,
          search: query,
          offset,
        })
      ).data,
  })

  function pickEntity(id: string) {
    setQuery(id)
    setEntity(id)
    setModeOverride(null)
  }

  // Exact or unique match from the single input → open timeline.
  useEffect(() => {
    if (!entities.data || entity) return
    const items = entities.data.items
    const q = query.trim()
    if (!items.length) return
    if (q && items.some((id) => id === q)) {
      pickEntity(q)
      return
    }
    if (items.length === 1) pickEntity(items[0])
  }, [entities.data, entity, query])

  const data = useQuery({
    queryKey: [base, "records", field, entity, anchor, state],
    enabled: !!field && !!entity,
    queryFn: async () =>
      (
        await apiClient.post<Timeline>(base + "/records", {
          entity_field: field,
          entity_id: entity,
          anchor_field: anchor || null,
          state_fields: state ? [state] : [],
        })
      ).data,
  })

  function applyQueryAsEntity() {
    const items = entities.data?.items ?? []
    const q = query.trim()
    const hit =
      items.find((id) => id === q) ||
      (items.length === 1 ? items[0] : undefined) ||
      items.find((id) => id.toLowerCase().includes(q.toLowerCase()))
    if (hit) pickEntity(hit)
  }

  const rows = data.data?.records ?? []
  const attributes = data.data?.attributes ?? []
  const summary = data.data?.summary
  const dated = rows.filter((r) => r.date !== null)
  const dates = dated.map((r) => Date.parse(r.date!))
  const lo = dates.length ? Math.min(...dates) : 0
  const hi = dates.length ? Math.max(...dates) : 0
  const absPlot = { w: 1000, left: 20, right: 980 } as const
  const x = (d: string) =>
    absPlot.left +
    ((Date.parse(d) - lo) / Math.max(1, hi - lo)) *
      (absPlot.right - absPlot.left)

  const preferredMode = useMemo<Mode>(() => {
    if (!data.data) return "phase"
    if (data.data.summary.dated_count > 0 && data.data.origin) return "relative"
    if (data.data.summary.dated_count > 0) return "absolute"
    return "phase"
  }, [data.data])
  const activeMode = modeOverride ?? preferredMode

  const phaseGroups = useMemo(() => {
    const order = [
      "baseline",
      "preoperative",
      "treatment",
      "postoperative",
      "followup",
    ]
    const map = new Map<string, RecordRow[]>()
    for (const r of rows) {
      const key = r.phase || "_none"
      if (!map.has(key)) map.set(key, [])
      map.get(key)!.push(r)
    }
    return [...map.entries()].sort((a, b) => {
      const ia = order.indexOf(a[0])
      const ib = order.indexOf(b[0])
      return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib)
    })
  }, [rows])

  const trends = useMemo(() => {
    const byLabel = new Map<string, RecordRow[]>()
    for (const r of rows.filter((x) => x.kind === "observation" || x.kind === "state")) {
      if (!byLabel.has(r.label)) byLabel.set(r.label, [])
      byLabel.get(r.label)!.push(r)
    }
    return [...byLabel.entries()]
      .filter(([, list]) => list.length >= 2)
      .slice(0, 12)
  }, [rows])

  function download() {
    if (!data.data) return
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(data.data, null, 2)], { type: "application/json" }),
    )
    const a = document.createElement("a")
    a.href = url
    a.download = "entity-timeline.json"
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-5 text-sm">
      <div className="space-y-3 rounded-lg border px-4 py-4">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
          <input
            className={selectClass + " min-w-[240px] flex-1"}
            list={listId}
            placeholder="患者 ID"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setOffset(0)
              setEntity("")
            }}
            onKeyDown={(e) => {
              if (e.key === "Enter") {
                e.preventDefault()
                applyQueryAsEntity()
              }
            }}
          />
          <datalist id={listId}>
            {entities.data?.items.map((id) => (
              <option key={id} value={id} />
            ))}
          </datalist>
          <span className="text-sm text-muted-foreground">
            ID 字段 · {fieldMeta?.label || "—"} · 不虚构日期
          </span>
          {(entities.data?.total ?? 0) > 100 && (
            <>
              <button
                type="button"
                className="text-sm"
                disabled={offset === 0}
                onClick={() => {
                  setOffset(Math.max(0, offset - 100))
                  setEntity("")
                }}
              >
                上一页
              </button>
              <button
                type="button"
                className="text-sm"
                disabled={offset + 100 >= (entities.data?.total ?? 0)}
                onClick={() => {
                  setOffset(offset + 100)
                  setEntity("")
                }}
              >
                下一页
              </button>
            </>
          )}
          <details className="text-sm">
            <summary className="cursor-pointer text-muted-foreground">
              高级
            </summary>
            <div className="mt-1 flex flex-wrap gap-2">
              <select
                className={selectClass}
                value={field}
                onChange={(e) => {
                  setField(e.target.value)
                  setEntity("")
                  setQuery("")
                  setOffset(0)
                  setModeOverride(null)
                }}
              >
                <option value="">实体 ID 字段</option>
                {fields.map((f) => (
                  <option key={f.field_id} value={f.field_id}>
                    {f.label}
                  </option>
                ))}
              </select>
              <select
                className={selectClass}
                value={anchor}
                onChange={(e) => setAnchor(e.target.value)}
              >
                <option value="">时间基准</option>
                {fields
                  .filter((f) => f.role === "anchor")
                  .map((f) => (
                    <option key={f.field_id} value={f.field_id}>
                      {f.label}
                    </option>
                  ))}
              </select>
              <select
                className={selectClass}
                value={state}
                onChange={(e) => setState(e.target.value)}
              >
                <option value="">状态字段</option>
                {fields
                  .filter((f) => f.role === "timed")
                  .map((f) => (
                    <option key={f.field_id} value={f.field_id}>
                      {f.label}
                    </option>
                  ))}
              </select>
            </div>
          </details>
        </div>
        {config.isError && (
          <p role="alert" className="text-sm">
            无法读取本体，请先生成并审核本体。
          </p>
        )}
        {cfgDiag && (
          <div className="flex flex-wrap gap-2 text-sm">
            {[
              ["总字段", cfgDiag.total_fields],
              ["可用", cfgDiag.usable_fields],
              ["确认", cfgDiag.confirmed_fields],
              ["锚点", cfgDiag.anchor_fields],
              ["观测", cfgDiag.timed_fields],
              ["待确认", cfgDiag.pending_fields],
            ].map(([k, v]) => (
              <span
                key={String(k)}
                className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5"
              >
                <span className="text-muted-foreground">{k}</span>
                <span className="font-semibold tabular-nums">{v ?? 0}</span>
              </span>
            ))}
          </div>
        )}
        {cfgDiag && cfgDiag.anchor_fields === 0 && cfgDiag.timed_fields === 0 && (
          <p className="text-sm">
            缺少时间语义。{" "}
            <Link to="/cognitive-v2" className="underline">
              去审核 →
            </Link>
          </p>
        )}
        {config.isSuccess && !fields.length && (
          <p className="text-sm">暂无可用字段。</p>
        )}
        {entities.isError && (
          <p role="alert" className="text-sm">
            实体列表读取失败。
          </p>
        )}
      </div>

      {data.isFetching && (
        <p className="text-sm text-muted-foreground">读取中…</p>
      )}
      {data.isError && (
        <p role="alert" className="text-sm">
          时间轴读取失败。
        </p>
      )}

      {data.data && (
        <div className="space-y-4 rounded-lg border px-4 py-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="min-w-0">
              <h2 className="truncate text-lg font-semibold">
                {entity}
                <span className="ml-2 text-sm font-normal text-muted-foreground">
                  {MODE_LABEL[activeMode]} · {data.data.origin ?? "无 T₀"}
                </span>
              </h2>
            </div>
            <div className="flex flex-wrap gap-2">
              {(["phase", "absolute", "relative"] as Mode[]).map((m) => (
                <button
                  key={m}
                  className={
                    "rounded-md border px-3 py-1.5 text-sm " +
                    (activeMode === m ? "bg-foreground text-background" : "")
                  }
                  onClick={() => setModeOverride(m)}
                >
                  {MODE_LABEL[m]}
                </button>
              ))}
              <button
                className="rounded-md border px-3 py-1.5 text-sm"
                onClick={download}
              >
                导出
              </button>
            </div>
          </div>

          {summary && (
            <div className="flex flex-wrap gap-2 text-sm">
              {[
                ["源行", data.data.diagnostics?.row_count ?? "—"],
                ["记录", rows.length],
                ["日期事件", summary.dated_count],
                ["阶段", summary.phase_count],
                ["属性", summary.attribute_count],
                ["观测", summary.observation_count + summary.state_count],
              ].map(([k, v]) => (
                <span
                  key={String(k)}
                  className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5"
                >
                  <span className="text-muted-foreground">{k}</span>
                  <span className="font-semibold tabular-nums">{v}</span>
                </span>
              ))}
            </div>
          )}

          {attributes.length > 0 && (
            <div className="flex flex-wrap gap-2 text-sm">
              {attributes.map((a) => (
                <span
                  key={a.field_id}
                  className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1.5"
                >
                  <span className="text-muted-foreground">{a.label}</span>
                  <span className="font-medium">{String(a.value)}</span>
                </span>
              ))}
            </div>
          )}

          <details
            className="rounded-md border px-3 py-2"
            open={rows.length <= 12}
          >
            <summary className="cursor-pointer text-sm font-medium">
              记录详情 · {rows.length} 条
              {attributes.length ? ` · 属性 ${attributes.length}` : ""}
            </summary>
            <div className="mt-3 max-h-64 overflow-auto">
              {rows.length === 0 ? (
                <p className="text-sm text-muted-foreground">暂无时间轴记录。</p>
              ) : (
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="text-muted-foreground">
                      {["字段", "类", "日期", "相对", "阶段", "质", "值"].map(
                        (h) => (
                          <th key={h} className="border-b py-1 pr-2 font-normal">
                            {h}
                          </th>
                        ),
                      )}
                    </tr>
                  </thead>
                  <tbody>
                    {rows.map((r, i) => (
                      <tr key={i} className="border-b border-border/40">
                        <td className="py-1 pr-2">{r.label}</td>
                        <td className="py-1 pr-2">{r.kind}</td>
                        <td className="py-1 pr-2 tabular-nums">
                          {r.date ?? "—"}
                        </td>
                        <td className="py-1 pr-2 tabular-nums">
                          {r.relative_day === null ? "—" : `D${r.relative_day}`}
                        </td>
                        <td className="py-1 pr-2">{phaseLabel(r.phase)}</td>
                        <td className="py-1 pr-2">{r.quality}</td>
                        <td className="py-1 pr-2 max-w-[12rem] truncate">
                          {String(r.value)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
          </details>

          {data.data.diagnostics?.hint && (
            <p className="text-sm text-muted-foreground">
              {data.data.diagnostics.hint}
            </p>
          )}
          {data.data.anchor_ambiguous && (
            <p className="text-sm">多个锚点日期，未自动选 T₀。</p>
          )}

          {activeMode !== "phase" && dated.length > 0 && (
            <svg
              viewBox={`0 0 ${absPlot.w} 96`}
              className="block w-full"
              style={{ aspectRatio: `${absPlot.w} / 96` }}
            >
              <line
                x1={absPlot.left}
                x2={absPlot.right}
                y1="48"
                y2="48"
                stroke="currentColor"
                opacity=".3"
                strokeWidth="1.5"
              />
              {dated.map((r, i) => {
                const cx = x(r.date!)
                const n = dated.length
                const anchor =
                  n <= 1
                    ? "middle"
                    : i === 0
                      ? "start"
                      : i === n - 1
                        ? "end"
                        : "middle"
                const above = i % 2 === 0
                return (
                  <g key={i}>
                    <circle cx={cx} cy="48" r="5.5" fill="currentColor" />
                    <title>
                      {r.label} {r.date}
                    </title>
                    <text
                      x={cx}
                      y={above ? 22 : 78}
                      fontSize="12"
                      textAnchor={anchor}
                      fill="currentColor"
                    >
                      {activeMode === "relative" && r.relative_day !== null
                        ? "D" + r.relative_day
                        : r.date}
                    </text>
                  </g>
                )
              })}
            </svg>
          )}

          {activeMode === "phase" && phaseGroups.length > 0 && (
            <div className="space-y-1.5">
              {phaseGroups.map(([phase, list]) => (
                <div key={phase} className="rounded border px-2 py-1.5">
                  <div className="mb-1 text-sm font-medium">
                    {phaseLabel(phase === "_none" ? null : phase)}
                    <span className="ml-1 text-muted-foreground font-normal">
                      {list.length}
                    </span>
                  </div>
                  <div className="flex flex-wrap gap-2 text-sm">
                    {list.map((r, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1 rounded bg-muted/40 px-1.5 py-1"
                      >
                        <span className="text-muted-foreground">{r.label}</span>
                        <span className="font-medium">{String(r.value)}</span>
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}

          {trends.length > 0 && (
            <div className="overflow-auto max-h-32">
              <table className="w-full text-left text-sm">
                <thead>
                  <tr className="text-muted-foreground">
                    <th className="border-b py-1 pr-2 font-normal">指标</th>
                    <th className="border-b py-1 font-normal">对比</th>
                  </tr>
                </thead>
                <tbody>
                  {trends.map(([label, list]) => (
                    <tr key={label} className="border-b border-border/40">
                      <td className="py-1 pr-2 align-top">{label}</td>
                      <td className="py-1">
                        <div className="flex flex-wrap gap-2">
                          {list.map((r, i) => (
                            <span key={i}>
                              <span className="text-muted-foreground">
                                {r.phase
                                  ? phaseLabel(r.phase)
                                  : r.date ??
                                    (r.relative_day !== null
                                      ? `D${r.relative_day}`
                                      : "—")}
                              </span>{" "}
                              <span className="font-medium">
                                {String(r.value)}
                              </span>
                            </span>
                          ))}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {rows.length === 0 && attributes.length === 0 && (
            <p className="text-sm">
              0 条记录。{" "}
              <Link to="/cognitive-v2" className="underline">
                去审核时间语义 →
              </Link>
            </p>
          )}
        </div>
      )}

      {data.data && (rows.length > 0 || attributes.length > 0) && (
        <TimelineStoryboard
          entityId={data.data.entity_id}
          origin={data.data.origin}
          records={rows}
        />
      )}
    </div>
  )
}

export function TimelinePage() {
  return (
    <WorkspaceLayout
      title="实体时间轴"
      description="按实体查看病程时间线与观测变化"
      toolbar={<WorkspaceScopeSelects />}
    >
      <DatasetSelector>
        {(p, d) => <Panel key={p + ":" + d} projectId={p} datasetId={d} />}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

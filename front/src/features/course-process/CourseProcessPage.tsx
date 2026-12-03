import { useMemo, useState } from "react"
import { isAxiosError } from "axios"
import { apiClient } from "@/api/client"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import {
  EntityTimelineBoard,
  boardOriginFromEvents,
  courseEventsToBoardRecords,
} from "@/components/entity-timeline-board"
import {
  findEntityRow,
  listEntityIds,
  parseCsv,
  preferEntityColumn,
  projectRow,
  splitHeaderAndRows,
  type CourseResult,
} from "./wideRowCourse"

type AiBrief = {
  summary: string
  milestones: string[]
  phases: { name: string; start: string; end: string }[]
  highlight_ids: string[]
  notes: string[]
  observation_series?: {
    label: string
    unit?: string
    source?: string
    points: { date: string; value: number }[]
  }[]
  model?: string
  provider?: string
}

const KIND_LABEL: Record<string, string> = {
  visit: "就诊",
  diagnosis: "诊断",
  order: "开立",
  lab: "检验",
  exam: "检查",
  pathology: "病理",
  surgery: "手术",
  followup: "随访",
  death: "死亡",
}

const KIND_COLOR: Record<string, string> = {
  visit: "#3d6b5a",
  diagnosis: "#5a6b3d",
  order: "#6b5a3d",
  lab: "#3d5a6b",
  exam: "#4a5d7a",
  pathology: "#6b3d5a",
  surgery: "#8b4513",
  followup: "#2f5d50",
  death: "#6b3d3d",
}

type Loaded = {
  fileName: string
  names: string[]
  aliases: string[][]
  data: string[][]
  entityIndex: number
  entityName: string
}

export function CourseProcessPage() {
  const [loaded, setLoaded] = useState<Loaded | null>(null)
  const [error, setError] = useState("")
  const [entityId, setEntityId] = useState("")
  const [result, setResult] = useState<CourseResult | null>(null)
  const [brief, setBrief] = useState<AiBrief | null>(null)
  const [briefLoading, setBriefLoading] = useState(false)
  const [briefError, setBriefError] = useState("")

  const suggestions = useMemo(() => {
    if (!loaded) return []
    return listEntityIds(loaded.data, loaded.entityIndex, entityId, 30).items
  }, [loaded, entityId])

  const boardRecords = useMemo(
    () =>
      result
        ? courseEventsToBoardRecords(
            result.events,
            brief?.highlight_ids ?? [],
          )
        : [],
    [result, brief],
  )
  const boardOrigin = useMemo(
    () => (result ? boardOriginFromEvents(result.events) : null),
    [result],
  )

  async function onFile(file: File | null) {
    setError("")
    setResult(null)
    setBrief(null)
    setBriefError("")
    setLoaded(null)
    setEntityId("")
    if (!file) return
    try {
      const text = await file.text()
      const rows = parseCsv(text)
      const { names, aliases, data } = splitHeaderAndRows(rows)
      const entity = preferEntityColumn(aliases, names)
      setLoaded({
        fileName: file.name,
        names,
        aliases,
        data,
        entityIndex: entity.index,
        entityName: entity.name,
      })
    } catch (e) {
      setError(e instanceof Error ? e.message : "CSV 解析失败")
    }
  }

  function runLookup(id?: string) {
    if (!loaded) {
      setError("请先导入 CSV")
      return
    }
    const needle = (id ?? entityId).trim()
    if (!needle) {
      setError("请输入患者 ID")
      return
    }
    setEntityId(needle)
    setBrief(null)
    setBriefError("")
    const idx = findEntityRow(loaded.data, loaded.entityIndex, needle)
    if (idx < 0) {
      setResult(null)
      setError("找不到该患者 ID")
      return
    }
    setError("")
    const row = loaded.data[idx]
    const width = loaded.names.length
    const padded =
      row.length >= width
        ? row.slice(0, width)
        : [...row, ...Array(width - row.length).fill("")]
    setResult(projectRow(padded, loaded.names, loaded.aliases, needle))
  }

  async function runAiBrief() {
    if (!result?.events.length) {
      setBriefError("请先查看患者病程")
      return
    }
    setBriefLoading(true)
    setBriefError("")
    try {
      const { data } = await apiClient.post<AiBrief>("/course-ai/brief", {
        entity_id: result.entity_id,
        attributes: result.attributes,
        events: result.events.map((e, i) => ({
          id: `e${i}`,
          kind: e.kind,
          date: e.date,
          title: e.title,
          detail: e.detail,
        })),
      })
      setBrief(data)
    } catch (e) {
      setBrief(null)
      if (isAxiosError(e)) {
        const detail = e.response?.data?.detail
        setBriefError(
          typeof detail === "string"
            ? detail
            : e.message || "AI 解读失败",
        )
      } else {
        setBriefError(e instanceof Error ? e.message : "AI 解读失败")
      }
    } finally {
      setBriefLoading(false)
    }
  }

  const events = result?.events ?? []

  return (
    <WorkspaceLayout
      title="宽表病程预览"
      description="导入 CSV → 患者 ID → 时间轴；可选 AI 解读（只总结，不编造日期/数值）"
    >
      <div className="space-y-5 text-sm">
        <div className="space-y-3 rounded-lg border px-4 py-4">
          <div className="flex flex-wrap items-center gap-3">
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-md border px-3 py-2 hover:bg-accent">
              <input
                type="file"
                accept=".csv,text/csv"
                className="hidden"
                onChange={(e) => void onFile(e.target.files?.[0] ?? null)}
              />
              导入 CSV
            </label>
            {loaded ? (
              <span className="text-muted-foreground">
                {loaded.fileName} · {loaded.data.length} 行 · 实体列{" "}
                {loaded.entityName}
              </span>
            ) : (
              <span className="text-muted-foreground">
                建议用 data/基线数据.基线.csv 或 基线-10.csv
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <input
              className="h-9 min-w-[280px] flex-1 rounded-md border bg-background px-3"
              list="course-local-ids"
              placeholder="患者 ID（patient_sn）"
              value={entityId}
              disabled={!loaded}
              onChange={(e) => {
                setEntityId(e.target.value)
                setResult(null)
                setError("")
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter") {
                  e.preventDefault()
                  runLookup()
                }
              }}
            />
            <datalist id="course-local-ids">
              {suggestions.map((id) => (
                <option key={id} value={id} />
              ))}
            </datalist>
            <button
              type="button"
              className="h-9 rounded-md border px-4 disabled:opacity-50"
              disabled={!loaded}
              onClick={() => runLookup()}
            >
              查看
            </button>
          </div>

          {loaded && !entityId && (
            <p className="text-muted-foreground">
              示例 ID：
              <button
                type="button"
                className="ml-1 underline"
                onClick={() =>
                  runLookup("f46d1c8eecdd2a035fc8e79a521a55c5")
                }
              >
                f46d1c8eecdd2a035fc8e79a521a55c5
              </button>
            </p>
          )}

          {error && (
            <p role="alert" className="text-destructive">
              {error}
            </p>
          )}
        </div>

        {result && (
          <div className="space-y-5">
            <div className="flex flex-wrap items-center gap-2 rounded-lg border px-4 py-3">
              {result.attributes.map((a) => (
                <span
                  key={a.label}
                  className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1"
                >
                  <span className="text-muted-foreground">{a.label}</span>
                  <span className="font-medium">{a.value}</span>
                </span>
              ))}
              <span className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1">
                <span className="text-muted-foreground">事件</span>
                <span className="font-semibold tabular-nums">
                  {result.summary.event_count}
                </span>
              </span>
              <span className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1">
                <span className="text-muted-foreground">跨度(天)</span>
                <span className="font-semibold tabular-nums">
                  {result.summary.span_days ?? "—"}
                </span>
              </span>
              <button
                type="button"
                className="ml-auto h-9 rounded-md border px-4 disabled:opacity-50"
                disabled={briefLoading || !events.length}
                onClick={() => void runAiBrief()}
              >
                {briefLoading ? "AI 解读中…" : "AI 解读"}
              </button>
            </div>

            {briefError && (
              <p role="alert" className="text-destructive">
                {briefError}
              </p>
            )}

            {brief && (
              <section className="space-y-3 rounded-lg border px-4 py-4">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h3 className="font-medium">AI 病程解读</h3>
                  {brief.model && (
                    <span className="text-xs text-muted-foreground">
                      {brief.model} · 不编造日期/数值
                    </span>
                  )}
                </div>
                <p className="leading-relaxed">{brief.summary}</p>
                {brief.milestones.length > 0 && (
                  <div>
                    <p className="mb-1 text-muted-foreground">关键里程碑</p>
                    <ul className="list-disc space-y-1 pl-5">
                      {brief.milestones.map((m) => (
                        <li key={m}>{m}</li>
                      ))}
                    </ul>
                  </div>
                )}
                {brief.phases.length > 0 && (
                  <div className="flex flex-wrap gap-2">
                    {brief.phases.map((p) => (
                      <span
                        key={`${p.name}-${p.start}`}
                        className="rounded-md border px-2.5 py-1"
                      >
                        <span className="font-medium">{p.name}</span>
                        <span className="ml-2 text-muted-foreground">
                          {p.start}
                          {p.end !== p.start ? ` → ${p.end}` : ""}
                        </span>
                      </span>
                    ))}
                  </div>
                )}
                {brief.notes.length > 0 && (
                  <ul className="space-y-1 text-muted-foreground">
                    {brief.notes.map((n) => (
                      <li key={n}>· {n}</li>
                    ))}
                  </ul>
                )}
              </section>
            )}

            {boardRecords.length > 0 && (
              <EntityTimelineBoard
                entityId={result.entity_id}
                origin={boardOrigin}
                records={boardRecords}
                title="Entity State Timeline"
                observationSeries={brief?.observation_series ?? []}
              />
            )}

            <section className="rounded-lg border px-4 py-4">
              <h3 className="mb-2 font-medium">事件明细</h3>
              {events.length === 0 ? (
                <p className="text-muted-foreground">{result.hint}</p>
              ) : (
                <div className="max-h-80 overflow-auto">
                  <table className="w-full text-left">
                    <thead>
                      <tr className="text-muted-foreground">
                        {["日期", "类型", "摘要", "详情"].map((h) => (
                          <th key={h} className="border-b py-1 pr-2 font-normal">
                            {h}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {events.map((e, i) => (
                        <tr key={`${e.date}-${e.kind}-${i}`} className="align-top">
                          <td className="border-b py-2 pr-2 tabular-nums whitespace-nowrap">
                            {e.date}
                          </td>
                          <td className="border-b py-2 pr-2 whitespace-nowrap">
                            <span
                              className="inline-block rounded px-1.5 py-0.5 text-xs text-white"
                              style={{
                                background: KIND_COLOR[e.kind] || "#555",
                              }}
                            >
                              {KIND_LABEL[e.kind] || e.kind}
                            </span>
                          </td>
                          <td className="border-b py-2 pr-2">{e.title}</td>
                          <td className="border-b py-2 pr-2 text-muted-foreground">
                            {e.detail || "—"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </section>
          </div>
        )}
      </div>
    </WorkspaceLayout>
  )
}

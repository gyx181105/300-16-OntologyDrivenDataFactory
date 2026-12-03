"use client"

/**
 * 本体字段映射表 —— 显示/轻编辑组件。
 * 对照「原始字段 → 业务名称 → 概念 → 时间语义 → 定义」，适合批量审核。
 */
import { useEffect, useMemo, useRef, useState } from "react"
import type {
  MappingConcept,
  MappingRow,
  MappingStatus,
  OntologyFieldMappingChange,
  TemporalPhase,
  TemporalRole,
} from "./types"
import "./ontology-field-mapping.css"

export interface OntologyFieldMappingProps {
  rows: MappingRow[]
  concepts: MappingConcept[]
  value?: MappingRow[]
  onChange?: (rows: MappingRow[], change: OntologyFieldMappingChange) => void
  onConfirmPending?: (fieldIds: string[]) => void
  className?: string
  readOnly?: boolean
  fieldIds?: ReadonlySet<string> | null
}

const STATUS_LABEL: Record<MappingStatus, string> = {
  pending: "待审核",
  confirmed: "已确认",
  rejected: "已拒绝",
}

const ROLE_LABEL: Record<TemporalRole, string> = {
  none: "非时间",
  anchor: "时间锚点",
  timed: "相对时间",
}

const PHASE_LABEL: Record<TemporalPhase, string> = {
  baseline: "基线",
  preoperative: "术前",
  postoperative: "术后",
  followup: "随访",
}

const PHASES: TemporalPhase[] = [
  "baseline",
  "preoperative",
  "postoperative",
  "followup",
]

type RowFilter = "all" | MappingStatus | "temporal" | "unlinked"

function isConfirmable(row: MappingRow): boolean {
  return Boolean(
    row.business_name.trim() && row.concept_id && row.description.trim(),
  )
}

function examplesText(row: MappingRow): string {
  if (!row.examples?.length) return "无示例"
  return row.examples.map(String).join(" · ")
}

function temporalSummary(
  row: MappingRow,
  names: Map<string, string>,
): string {
  if (row.temporal_role === "none") return "—"
  if (row.temporal_role === "anchor") return "时间锚点"
  const phase = row.phase ? PHASE_LABEL[row.phase] : "阶段未定"
  const ref = row.time_ref
    ? `→ ${names.get(row.time_ref) ?? row.time_ref}`
    : "未挂接"
  return `${phase} · ${ref}`
}

export function OntologyFieldMapping({
  rows,
  concepts,
  value,
  onChange,
  onConfirmPending,
  className,
  readOnly = false,
  fieldIds = null,
}: OntologyFieldMappingProps) {
  const [inner, setInner] = useState(rows)
  const [search, setSearch] = useState("")
  const [filter, setFilter] = useState<RowFilter>("all")
  const [selected, setSelected] = useState<Set<string>>(() => new Set())
  const selectAllRef = useRef<HTMLInputElement>(null)

  const data = value ?? inner
  const names = useMemo(
    () => new Map(data.map((row) => [row.field_id, row.name])),
    [data],
  )
  const anchors = useMemo(
    () => data.filter((row) => row.temporal_role === "anchor"),
    [data],
  )

  const commit = (
    next: MappingRow[],
    change: OntologyFieldMappingChange,
  ) => {
    if (value == null) setInner(next)
    onChange?.(next, change)
  }

  const patchRow = (
    fieldId: string,
    patch: OntologyFieldMappingChange["patch"],
  ) => {
    if (readOnly) return
    const next = data.map((row) => {
      if (row.field_id !== fieldId) return row
      const merged = { ...row, ...patch }
      if (merged.temporal_role !== "timed") {
        merged.time_ref = null
        if (merged.temporal_role === "none") merged.phase = null
      }
      return merged
    })
    commit(next, { field_id: fieldId, patch })
  }

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase()
    return data.filter((row) => {
      if (fieldIds && !fieldIds.has(row.field_id)) return false
      if (filter === "temporal" && row.temporal_role === "none") return false
      if (
        filter === "unlinked" &&
        !(row.temporal_role === "timed" && !row.time_ref)
      ) {
        return false
      }
      if (
        filter !== "all" &&
        filter !== "temporal" &&
        filter !== "unlinked" &&
        row.status !== filter
      ) {
        return false
      }
      if (!q) return true
      const hay =
        `${row.name} ${row.business_name} ${row.description} ${temporalSummary(row, names)}`.toLowerCase()
      return hay.includes(q)
    })
  }, [data, fieldIds, filter, search, names])

  const visibleIds = useMemo(
    () => visible.map((row) => row.field_id),
    [visible],
  )

  useEffect(() => {
    const allowed = new Set(visibleIds)
    setSelected((prev) => {
      let changed = false
      const next = new Set<string>()
      for (const id of prev) {
        if (allowed.has(id)) next.add(id)
        else changed = true
      }
      return changed ? next : prev
    })
  }, [visibleIds])

  const selectedVisible = useMemo(
    () => visible.filter((row) => selected.has(row.field_id)),
    [visible, selected],
  )

  const allVisibleSelected =
    visible.length > 0 && selectedVisible.length === visible.length
  const someVisibleSelected =
    selectedVisible.length > 0 && selectedVisible.length < visible.length

  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate = someVisibleSelected
    }
  }, [someVisibleSelected])

  const stats = useMemo(() => {
    const confirmed = data.filter((r) => r.status === "confirmed").length
    const rejected = data.filter((r) => r.status === "rejected").length
    const pending = data.filter((r) => r.status === "pending").length
    const temporal = data.filter((r) => r.temporal_role !== "none").length
    const unlinked = data.filter(
      (r) => r.temporal_role === "timed" && !r.time_ref,
    ).length
    return { confirmed, rejected, pending, total: data.length, temporal, unlinked }
  }, [data])

  const confirmableSelected = selectedVisible.filter(isConfirmable)

  const toggleRow = (fieldId: string) => {
    setSelected((prev) => {
      const next = new Set(prev)
      if (next.has(fieldId)) next.delete(fieldId)
      else next.add(fieldId)
      return next
    })
  }

  const toggleSelectAllVisible = () => {
    if (allVisibleSelected) {
      setSelected(new Set())
      return
    }
    setSelected(new Set(visibleIds))
  }

  const applyStatusToIds = (ids: string[], status: MappingStatus) => {
    if (readOnly || !ids.length) return
    const idSet = new Set(ids)
    const next = data.map((row) =>
      idSet.has(row.field_id) ? { ...row, status } : row,
    )
    commit(next, { field_id: ids[0]!, patch: { status } })
    if (status === "confirmed") onConfirmPending?.(ids)
  }

  const colCount = readOnly ? 7 : 8

  return (
    <div className={["ofd", "ofd-shell", className].filter(Boolean).join(" ")}>
      <div className="ofd-toolbar">
        <div className="ofd-stats">
          <span>
            已确认 <strong>{stats.confirmed}</strong> / {stats.total}
          </span>
          <span>
            待审核 <strong>{stats.pending}</strong>
          </span>
          <span>
            时间相关 <strong>{stats.temporal}</strong>
          </span>
          <span>
            未挂接 <strong>{stats.unlinked}</strong>
          </span>
          {!readOnly && selectedVisible.length > 0 && (
            <span>
              已选 <strong>{selectedVisible.length}</strong>
            </span>
          )}
        </div>
        <div className="ofd-actions">
          <input
            className="ofd-input"
            placeholder="搜索字段或业务名称"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <select
            className="ofd-select"
            value={filter}
            onChange={(e) => setFilter(e.target.value as RowFilter)}
            aria-label="按状态筛选"
          >
            <option value="all">全部状态</option>
            <option value="pending">待审核</option>
            <option value="confirmed">已确认</option>
            <option value="rejected">已拒绝</option>
            <option value="temporal">时间相关</option>
            <option value="unlinked">未挂接时间</option>
          </select>
          {!readOnly && (
            <>
              <button
                type="button"
                className="ofd-btn"
                disabled={!confirmableSelected.length}
                onClick={() =>
                  applyStatusToIds(
                    confirmableSelected.map((r) => r.field_id),
                    "confirmed",
                  )
                }
              >
                批量确认
              </button>
              <button
                type="button"
                className="ofd-btn"
                disabled={!selectedVisible.length}
                onClick={() =>
                  applyStatusToIds(
                    selectedVisible.map((r) => r.field_id),
                    "rejected",
                  )
                }
              >
                批量拒绝
              </button>
              <button
                type="button"
                className="ofd-btn"
                disabled={!selectedVisible.length}
                onClick={() =>
                  applyStatusToIds(
                    selectedVisible.map((r) => r.field_id),
                    "pending",
                  )
                }
              >
                批量待审
              </button>
            </>
          )}
        </div>
      </div>

      <p className="ofd-hint">
        字段业务语义（含时间角色）在同一张表审核。相对时间字段可挂接到时间锚点；不确定时保持未挂接。
      </p>

      <div className="ofd-table-wrap">
        <table className="ofd-table">
          <colgroup>
            {!readOnly && <col className="ofd-col-check" />}
            <col className="ofd-col-field" />
            <col className="ofd-col-name" />
            <col className="ofd-col-concept" />
            <col className="ofd-col-temporal" />
            <col className="ofd-col-desc" />
            <col className="ofd-col-status" />
            {!readOnly && <col className="ofd-col-actions" />}
          </colgroup>
          <thead>
            <tr>
              {!readOnly && (
                <th className="ofd-th-check">
                  <input
                    ref={selectAllRef}
                    type="checkbox"
                    className="ofd-check"
                    checked={allVisibleSelected}
                    disabled={!visible.length}
                    onChange={toggleSelectAllVisible}
                    aria-label="全选当前筛选"
                  />
                </th>
              )}
              <th>原始字段</th>
              <th>业务名称</th>
              <th>所属概念</th>
              <th>时间语义</th>
              <th>语义定义</th>
              <th>状态</th>
              {!readOnly && <th>操作</th>}
            </tr>
          </thead>
          <tbody>
            {visible.length === 0 && (
              <tr>
                <td colSpan={colCount}>当前筛选下无字段</td>
              </tr>
            )}
            {visible.map((row) => {
              const checked = selected.has(row.field_id)
              return (
                <tr
                  key={row.field_id}
                  className={[
                    row.status === "confirmed"
                      ? "is-confirmed"
                      : row.status === "rejected"
                        ? "is-rejected"
                        : undefined,
                    checked ? "is-selected" : undefined,
                  ]
                    .filter(Boolean)
                    .join(" ") || undefined}
                >
                  {!readOnly && (
                    <td className="ofd-td-check">
                      <input
                        type="checkbox"
                        className="ofd-check"
                        checked={checked}
                        onChange={() => toggleRow(row.field_id)}
                        aria-label={`选择 ${row.name}`}
                      />
                    </td>
                  )}
                  <td>
                    <div className="ofd-field-name">{row.name}</div>
                    <div className="ofd-meta">
                      {row.physical_type} · {examplesText(row)}
                    </div>
                  </td>
                  <td>
                    {readOnly ? (
                      row.business_name || "—"
                    ) : (
                      <input
                        className="ofd-cell-input"
                        value={row.business_name}
                        onChange={(e) =>
                          patchRow(row.field_id, {
                            business_name: e.target.value,
                            status: "pending",
                          })
                        }
                        aria-label={`${row.name} 业务名称`}
                      />
                    )}
                  </td>
                  <td>
                    {readOnly ? (
                      concepts.find((c) => c.id === row.concept_id)?.label ??
                      "未确定"
                    ) : (
                      <select
                        className="ofd-cell-select"
                        value={row.concept_id ?? ""}
                        onChange={(e) =>
                          patchRow(row.field_id, {
                            concept_id: e.target.value || null,
                            status: "pending",
                          })
                        }
                        aria-label={`${row.name} 所属概念`}
                      >
                        <option value="">未确定</option>
                        {concepts.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.label}
                          </option>
                        ))}
                      </select>
                    )}
                  </td>
                  <td>
                    {readOnly ? (
                      <span className="ofd-temporal-summary">
                        {temporalSummary(row, names)}
                      </span>
                    ) : (
                      <div className="ofd-temporal">
                        <select
                          className="ofd-cell-select"
                          value={row.temporal_role}
                          onChange={(e) =>
                            patchRow(row.field_id, {
                              temporal_role: e.target.value as TemporalRole,
                              status: "pending",
                            })
                          }
                          aria-label={`${row.name} 时间角色`}
                        >
                          {(Object.keys(ROLE_LABEL) as TemporalRole[]).map(
                            (role) => (
                              <option key={role} value={role}>
                                {ROLE_LABEL[role]}
                              </option>
                            ),
                          )}
                        </select>
                        {row.temporal_role === "timed" && (
                          <>
                            <select
                              className="ofd-cell-select"
                              value={row.phase ?? ""}
                              onChange={(e) =>
                                patchRow(row.field_id, {
                                  phase: (e.target.value ||
                                    null) as TemporalPhase | null,
                                  status: "pending",
                                })
                              }
                              aria-label={`${row.name} 阶段`}
                            >
                              <option value="">阶段未知</option>
                              {PHASES.map((phase) => (
                                <option key={phase} value={phase}>
                                  {PHASE_LABEL[phase]}
                                </option>
                              ))}
                            </select>
                            <select
                              className="ofd-cell-select"
                              value={row.time_ref ?? ""}
                              onChange={(e) =>
                                patchRow(row.field_id, {
                                  time_ref: e.target.value || null,
                                  status: "pending",
                                })
                              }
                              aria-label={`${row.name} 时间来源`}
                            >
                              <option value="">未挂接</option>
                              {anchors
                                .filter((a) => a.field_id !== row.field_id)
                                .map((a) => (
                                  <option key={a.field_id} value={a.field_id}>
                                    {a.business_name || a.name}
                                  </option>
                                ))}
                            </select>
                          </>
                        )}
                      </div>
                    )}
                  </td>
                  <td className="ofd-td-desc">
                    {readOnly ? (
                      row.description || "—"
                    ) : (
                      <textarea
                        className="ofd-cell-area"
                        rows={2}
                        value={row.description}
                        onChange={(e) =>
                          patchRow(row.field_id, {
                            description: e.target.value,
                            status: "pending",
                          })
                        }
                        aria-label={`${row.name} 语义定义`}
                      />
                    )}
                  </td>
                  <td>
                    <span className={`ofd-status is-${row.status}`}>
                      {STATUS_LABEL[row.status]}
                    </span>
                  </td>
                  {!readOnly && (
                    <td>
                      <div className="ofd-row-actions">
                        <button
                          type="button"
                          className="ofd-btn"
                          disabled={!isConfirmable(row)}
                          title={
                            !isConfirmable(row)
                              ? "请先填完整业务名称、概念与定义"
                              : undefined
                          }
                          onClick={() =>
                            patchRow(row.field_id, { status: "confirmed" })
                          }
                        >
                          确认
                        </button>
                        <button
                          type="button"
                          className="ofd-btn"
                          onClick={() =>
                            patchRow(row.field_id, { status: "rejected" })
                          }
                        >
                          拒绝
                        </button>
                        <button
                          type="button"
                          className="ofd-btn"
                          onClick={() =>
                            patchRow(row.field_id, { status: "pending" })
                          }
                        >
                          待审
                        </button>
                      </div>
                    </td>
                  )}
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </div>
  )
}

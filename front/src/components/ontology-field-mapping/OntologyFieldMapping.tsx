"use client";

/**
 * 本体字段映射表 —— 显示/轻编辑组件。
 * 用对照表表达「原始字段 → 业务名称 → 所属概念 → 语义定义」，
 * 适合批量审核；不含生成任务与 API。
 */
import { useEffect, useMemo, useRef, useState } from "react";
import type {
  MappingConcept,
  MappingRow,
  MappingStatus,
  OntologyFieldMappingChange,
} from "./types";
import "./ontology-field-mapping.css";

export interface OntologyFieldMappingProps {
  rows: MappingRow[];
  concepts: MappingConcept[];
  /** 受控；不传则内部自管 */
  value?: MappingRow[];
  onChange?: (rows: MappingRow[], change: OntologyFieldMappingChange) => void;
  onConfirmPending?: (fieldIds: string[]) => void;
  className?: string;
  /** 只读演示 */
  readOnly?: boolean;
  /** 仅显示这些 field_id（图谱/看板筛选）；不传则显示全部 */
  fieldIds?: ReadonlySet<string> | null;
}

const STATUS_LABEL: Record<MappingStatus, string> = {
  pending: "待审核",
  confirmed: "已确认",
  rejected: "已拒绝",
};

function isConfirmable(row: MappingRow): boolean {
  return Boolean(
    row.business_name.trim() && row.concept_id && row.description.trim(),
  );
}

function examplesText(row: MappingRow): string {
  if (!row.examples?.length) return "无示例";
  return row.examples.map(String).join(" · ");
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
  const [inner, setInner] = useState(rows);
  const [search, setSearch] = useState("");
  const [filter, setFilter] = useState<"all" | MappingStatus>("all");
  const [selected, setSelected] = useState<Set<string>>(() => new Set());
  const selectAllRef = useRef<HTMLInputElement>(null);

  const data = value ?? inner;

  const commit = (
    next: MappingRow[],
    change: OntologyFieldMappingChange,
  ) => {
    if (value == null) setInner(next);
    onChange?.(next, change);
  };

  const patchRow = (
    fieldId: string,
    patch: OntologyFieldMappingChange["patch"],
  ) => {
    if (readOnly) return;
    const next = data.map((row) =>
      row.field_id === fieldId ? { ...row, ...patch } : row,
    );
    commit(next, { field_id: fieldId, patch });
  };

  const visible = useMemo(() => {
    const q = search.trim().toLowerCase();
    return data.filter((row) => {
      if (fieldIds && !fieldIds.has(row.field_id)) return false;
      if (filter !== "all" && row.status !== filter) return false;
      if (!q) return true;
      const hay = `${row.name} ${row.business_name} ${row.description}`.toLowerCase();
      return hay.includes(q);
    });
  }, [data, fieldIds, filter, search]);

  const visibleIds = useMemo(
    () => visible.map((row) => row.field_id),
    [visible],
  );

  // 筛选变化后丢掉不可见行的勾选，避免误操作
  useEffect(() => {
    const allowed = new Set(visibleIds);
    setSelected((prev) => {
      let changed = false;
      const next = new Set<string>();
      for (const id of prev) {
        if (allowed.has(id)) next.add(id);
        else changed = true;
      }
      return changed ? next : prev;
    });
  }, [visibleIds]);

  const selectedVisible = useMemo(
    () => visible.filter((row) => selected.has(row.field_id)),
    [visible, selected],
  );

  const allVisibleSelected =
    visible.length > 0 && selectedVisible.length === visible.length;
  const someVisibleSelected =
    selectedVisible.length > 0 && selectedVisible.length < visible.length;

  useEffect(() => {
    if (selectAllRef.current) {
      selectAllRef.current.indeterminate = someVisibleSelected;
    }
  }, [someVisibleSelected]);

  const stats = useMemo(() => {
    const confirmed = data.filter((r) => r.status === "confirmed").length;
    const rejected = data.filter((r) => r.status === "rejected").length;
    const pending = data.filter((r) => r.status === "pending").length;
    return { confirmed, rejected, pending, total: data.length };
  }, [data]);

  const confirmableSelected = selectedVisible.filter(isConfirmable);

  const toggleRow = (fieldId: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(fieldId)) next.delete(fieldId);
      else next.add(fieldId);
      return next;
    });
  };

  const toggleSelectAllVisible = () => {
    if (allVisibleSelected) {
      setSelected(new Set());
      return;
    }
    setSelected(new Set(visibleIds));
  };

  const applyStatusToIds = (ids: string[], status: MappingStatus) => {
    if (readOnly || !ids.length) return;
    const idSet = new Set(ids);
    const next = data.map((row) =>
      idSet.has(row.field_id) ? { ...row, status } : row,
    );
    commit(next, { field_id: ids[0]!, patch: { status } });
    if (status === "confirmed") onConfirmPending?.(ids);
  };

  const confirmSelected = () => {
    applyStatusToIds(
      confirmableSelected.map((r) => r.field_id),
      "confirmed",
    );
  };

  const rejectSelected = () => {
    applyStatusToIds(
      selectedVisible.map((r) => r.field_id),
      "rejected",
    );
  };

  const pendingSelected = () => {
    applyStatusToIds(
      selectedVisible.map((r) => r.field_id),
      "pending",
    );
  };

  const colCount = readOnly ? 6 : 7;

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
            已拒绝 <strong>{stats.rejected}</strong>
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
            onChange={(e) => setFilter(e.target.value as typeof filter)}
            aria-label="按状态筛选"
          >
            <option value="all">全部状态</option>
            <option value="pending">待审核</option>
            <option value="confirmed">已确认</option>
            <option value="rejected">已拒绝</option>
          </select>
          {!readOnly && (
            <>
              <button
                type="button"
                className="ofd-btn"
                disabled={!confirmableSelected.length}
                onClick={confirmSelected}
                title={
                  !selectedVisible.length
                    ? "请先勾选字段"
                    : !confirmableSelected.length
                      ? "所选字段需填完整业务名称、概念与定义后才能确认"
                      : `确认已选 ${confirmableSelected.length} 条`
                }
              >
                批量确认
              </button>
              <button
                type="button"
                className="ofd-btn"
                disabled={!selectedVisible.length}
                onClick={rejectSelected}
                title={
                  !selectedVisible.length
                    ? "请先勾选字段"
                    : `拒绝已选 ${selectedVisible.length} 条`
                }
              >
                批量拒绝
              </button>
              <button
                type="button"
                className="ofd-btn"
                disabled={!selectedVisible.length}
                onClick={pendingSelected}
                title={
                  !selectedVisible.length
                    ? "请先勾选字段"
                    : `设为待审 ${selectedVisible.length} 条`
                }
              >
                批量待审
              </button>
            </>
          )}
        </div>
      </div>

      <p className="ofd-hint">
        对照表：原始字段 → 业务名称 → 所属概念 → 语义定义。勾选后可批量改状态；点击单元格即可改；确认/拒绝只改状态，需由业务页统一保存。
      </p>

      <div className="ofd-table-wrap">
        <table className="ofd-table">
          <colgroup>
            {!readOnly && <col className="ofd-col-check" />}
            <col className="ofd-col-field" />
            <col className="ofd-col-name" />
            <col className="ofd-col-concept" />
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
                    title="全选当前筛选"
                  />
                </th>
              )}
              <th>原始字段</th>
              <th>业务名称</th>
              <th>所属概念</th>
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
              const checked = selected.has(row.field_id);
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
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

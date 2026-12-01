"use client"

/**
 * 本体草案视图（显示组件）：实体看板 / 本体图谱 / 字段映射 / 规则 同级切换。
 * 不含生成任务、API；调用方传入草案数据即可。
 */
import { useEffect, useMemo, useState } from "react"
import { DraftGraph } from "./DraftGraph"
import { EntityBoard } from "./EntityBoard"
import type { Field, OntologyDraftLike } from "./viewModel"
import { buildOntologyViewModel, fieldIdsForSelection } from "./viewModel"
import "./ontology-draft-view.css"

export type DraftTab = "board" | "graph" | "mappings" | "rules"

export type OntologyDraftViewProps = {
  draft: OntologyDraftLike
  fields?: Field[]
  defaultTab?: DraftTab
  className?: string
  /** 受控选中概念；不传则内部自管 */
  selectedConceptIds?: string[]
  onSelectConcepts?: (conceptIds: string[]) => void
  /** 受控页签；不传则内部自管 */
  tab?: DraftTab
  onTabChange?: (tab: DraftTab) => void
}

export function OntologyDraftView({
  draft,
  fields = [],
  defaultTab = "board",
  className,
  selectedConceptIds,
  onSelectConcepts,
  tab,
  onTabChange,
}: OntologyDraftViewProps) {
  const [innerTab, setInnerTab] = useState<DraftTab>(defaultTab)
  const [innerSelected, setInnerSelected] = useState<string[]>([])

  const resultTab = tab ?? innerTab
  const selected = selectedConceptIds ?? innerSelected

  useEffect(() => {
    if (tab == null) setInnerTab(defaultTab)
  }, [defaultTab, tab])

  const setTab = (next: DraftTab) => {
    onTabChange?.(next)
    if (tab == null) setInnerTab(next)
  }

  const setSelected = (ids: string[]) => {
    onSelectConcepts?.(ids)
    if (selectedConceptIds == null) setInnerSelected(ids)
  }

  const selectConcepts = (conceptIds: string[], nextTab?: DraftTab) => {
    setSelected(conceptIds)
    if (nextTab) setTab(nextTab)
  }

  const model = useMemo(
    () => buildOntologyViewModel(draft, fields),
    [draft, fields],
  )
  const selectedSet = useMemo(() => new Set(selected), [selected])
  const filteredFieldIds = useMemo(
    () => fieldIdsForSelection(model, selectedSet),
    [model, selectedSet],
  )
  const visibleFields = useMemo(() => {
    if (!filteredFieldIds) return fields
    return fields.filter((field) => filteredFieldIds.has(field.field_id))
  }, [fields, filteredFieldIds])

  const label = (id: string | null) =>
    (id && model.concept_by_id[id]?.label) || id || "未确定"
  const selectedLabels = selected.map((id) => model.concept_by_id[id]?.label ?? id)

  const tabs: { id: DraftTab; title: string }[] = [
    { id: "board", title: "实体看板" },
    { id: "graph", title: "本体图谱" },
    { id: "mappings", title: `字段映射 (${fields.length})` },
    { id: "rules", title: `规则 (${draft.rules.length})` },
  ]

  return (
    <div className={["odv", "odv-shell", className].filter(Boolean).join(" ")}>
      <div className="odv-header">
        <div>
          <h3 className="odv-title">草案视图</h3>
          <p className="odv-subtitle">
            实体看板、本体图谱、字段映射、规则同级切换；点概念可带着筛选查看映射。
          </p>
        </div>
        <div className="odv-tabs">
          {tabs.map((item) => (
            <button
              key={item.id}
              type="button"
              className={"odv-tab" + (resultTab === item.id ? " is-active" : "")}
              onClick={() => setTab(item.id)}
            >
              {item.title}
            </button>
          ))}
          {selected.length > 0 && (
            <button type="button" className="odv-tab" onClick={() => setSelected([])}>
              清除筛选
            </button>
          )}
        </div>
      </div>

      {selected.length > 0 && (
        <p className="odv-filter">
          当前筛选：{selectedLabels.join("、")}
          {resultTab === "mappings"
            ? ` · 显示 ${visibleFields.length} / ${fields.length} 字段`
            : ""}
        </p>
      )}

      {resultTab === "board" && (
        <EntityBoard
          model={model}
          selectedConceptIds={selectedSet}
          onSelectConcepts={(ids) => selectConcepts(ids, "mappings")}
        />
      )}
      {resultTab === "graph" && (
        <DraftGraph
          model={model}
          selectedConceptIds={selectedSet}
          onSelectConcepts={(ids) => selectConcepts(ids, ids.length ? "mappings" : undefined)}
        />
      )}
      {resultTab === "mappings" && (
        <div className="odv-table-wrap">
          <table className="odv-table">
            <thead>
              <tr>
                {["原始字段", "推断类型", "字段示例", "业务概念", "语义说明"].map((h) => (
                  <th key={h}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visibleFields.length === 0 && (
                <tr>
                  <td colSpan={5}>当前筛选下无字段，请清除筛选或改选概念。</td>
                </tr>
              )}
              {visibleFields.map((f) => {
                const m = draft.mappings.find((x) => x.field_id === f.field_id)
                return (
                  <tr key={f.field_id}>
                    <td>{f.name}</td>
                    <td>{f.physical_type}</td>
                    <td className="odv-examples">
                      {f.examples?.length
                        ? f.examples.map(String).join(" · ")
                        : "无有效样本"}
                    </td>
                    <td>{label(m?.concept_id ?? null)}</td>
                    <td>{m?.description}</td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
      {resultTab === "rules" && (
        <div className="odv-rules">
          {draft.rules.length === 0 && <p className="odv-muted">暂无有依据的规则</p>}
          {draft.rules.map((r, i) => (
            <button
              key={i}
              type="button"
              className={"odv-rule" + (selectedSet.has(r.concept_id) ? " is-selected" : "")}
              onClick={() => selectConcepts([r.concept_id], "mappings")}
            >
              {label(r.concept_id)}：{r.description}
            </button>
          ))}
        </div>
      )}
    </div>
  )
}

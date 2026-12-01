import type { CrossRelation, EntityCard, OntologyViewModel } from "./viewModel"

type Props = {
  model: OntologyViewModel
  selectedConceptIds: ReadonlySet<string>
  onSelectConcepts: (conceptIds: string[]) => void
}

function rulePreview(entity: EntityCard): string | null {
  if (!entity.rules.length) return null
  const text = entity.rules[0]!.description
  return entity.rules.length > 1 ? `${text}（+${entity.rules.length - 1}）` : text
}

export function EntityBoard({ model, selectedConceptIds, onSelectConcepts }: Props) {
  if (!model.entities.length) {
    return <p className="odv-muted">暂无可展示的实体概念。</p>
  }

  const relatedEdges = (entityId: string): CrossRelation[] =>
    model.cross_relations.filter((r) => r.subject === entityId || r.object === entityId)

  return (
    <div className="odv-board">
      <p className="odv-board-meta">
        {model.entities.length} 个实体卡 · 属性边 {model.attribute_relation_count} · 跨实体关系{" "}
        {model.cross_relations.length}
        {model.orphan_concept_ids.length ? ` · 未归类 ${model.orphan_concept_ids.length}` : ""}
      </p>
      <div className="odv-board-grid">
        {model.entities.map((entity) => {
          const selected = selectedConceptIds.has(entity.concept_id)
          const edges = relatedEdges(entity.concept_id)
          const preview = rulePreview(entity)
          return (
            <button
              key={entity.concept_id}
              type="button"
              onClick={() => onSelectConcepts([entity.concept_id])}
              className={"odv-card" + (selected ? " is-selected" : "")}
            >
              <div className="odv-card-top">
                <div className="odv-card-main">
                  <div className="odv-card-label">{entity.label}</div>
                  <p className="odv-card-desc">{entity.description}</p>
                </div>
                <div className="odv-card-stats">
                  <div>{entity.field_ids.length} 字段</div>
                  <div>{entity.attributes.length} 属性</div>
                </div>
              </div>

              {entity.attributes.length > 0 && (
                <div className="odv-chips">
                  {entity.attributes.slice(0, 12).map((attr) => {
                    const attrSelected = selectedConceptIds.has(attr.concept_id)
                    return (
                      <span
                        key={attr.concept_id}
                        role="button"
                        tabIndex={0}
                        className={"odv-chip" + (attrSelected ? " is-selected" : "")}
                        title={attr.description}
                        onClick={(event) => {
                          event.stopPropagation()
                          onSelectConcepts([attr.concept_id])
                        }}
                        onKeyDown={(event) => {
                          if (event.key === "Enter" || event.key === " ") {
                            event.preventDefault()
                            event.stopPropagation()
                            onSelectConcepts([attr.concept_id])
                          }
                        }}
                      >
                        {attr.label}
                      </span>
                    )
                  })}
                  {entity.attributes.length > 12 && (
                    <span className="odv-muted-xs">+{entity.attributes.length - 12}</span>
                  )}
                </div>
              )}

              {edges.length > 0 && (
                <div className="odv-card-edges">
                  {edges.slice(0, 3).map((edge) => (
                    <div
                      key={edge.id}
                      role="button"
                      tabIndex={0}
                      className="odv-edge-line"
                      onClick={(event) => {
                        event.stopPropagation()
                        onSelectConcepts([edge.subject, edge.object])
                      }}
                      onKeyDown={(event) => {
                        if (event.key === "Enter" || event.key === " ") {
                          event.preventDefault()
                          event.stopPropagation()
                          onSelectConcepts([edge.subject, edge.object])
                        }
                      }}
                    >
                      {edge.subject_label} → {edge.predicate} → {edge.object_label}
                    </div>
                  ))}
                  {edges.length > 3 && (
                    <div className="odv-muted-xs">另有 {edges.length - 3} 条跨实体关系</div>
                  )}
                </div>
              )}

              {preview && <div className="odv-rule-preview">规则 · {preview}</div>}
            </button>
          )
        })}
      </div>
    </div>
  )
}

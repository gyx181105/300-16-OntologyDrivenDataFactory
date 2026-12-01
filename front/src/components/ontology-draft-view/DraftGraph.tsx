import { lazy, Suspense, useMemo } from "react"
import { toKnowledgeGraph } from "./toKnowledgeGraph"
import type { OntologyViewModel } from "./viewModel"

const KnowledgeGraph = lazy(() =>
  import("../knowledge-graph/KnowledgeGraph").then((module) => ({
    default: module.KnowledgeGraph,
  })),
)

type Props = {
  model: OntologyViewModel
  selectedConceptIds: ReadonlySet<string>
  onSelectConcepts: (conceptIds: string[]) => void
}

export function DraftGraph({ model, selectedConceptIds, onSelectConcepts }: Props) {
  const { nodes, edges } = useMemo(() => toKnowledgeGraph(model), [model])
  const selectedId =
    selectedConceptIds.size >= 1 ? [...selectedConceptIds][0]! : null

  if (!nodes.length) {
    return <div className="odv-empty">暂无可画节点。请切回实体看板。</div>
  }

  return (
    <div className="odv-graph">
      <p className="odv-muted-xs">
        本体图谱（概念与跨实体关系；属性结构见看板）· {nodes.length} 节点 · {edges.length} 边
        {model.attribute_relation_count
          ? ` · 属性边 ${model.attribute_relation_count} 已收进看板`
          : ""}
      </p>
      <div className="odv-graph-wrap">
        <Suspense fallback={<div className="odv-graph-loading">加载本体图谱…</div>}>
          <KnowledgeGraph
            nodes={nodes}
            edges={edges}
            selectedId={selectedId}
            onSelect={(id) => {
              if (id == null) onSelectConcepts([])
              else onSelectConcepts([id])
            }}
            defaultLayout="force"
          />
        </Suspense>
      </div>
    </div>
  )
}

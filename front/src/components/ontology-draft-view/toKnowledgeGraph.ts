import type { KgEdge, KgNode } from "../knowledge-graph"
import type { OntologyViewModel } from "./viewModel"

/** 与设计库 demo 同风格的类型色轮，按实体稳定取色。 */
const PALETTE = [
  "#5B8DEF",
  "#3D9B8F",
  "#E07A5F",
  "#C4A35A",
  "#6C8CFF",
  "#E06C75",
  "#8B8B8B",
  "#D4A017",
] as const

function colorFor(id: string): string {
  let hash = 0
  for (let i = 0; i < id.length; i += 1) hash = (hash * 31 + id.charCodeAt(i)) >>> 0
  return PALETTE[hash % PALETTE.length]!
}

/**
 * 整表本体视图模型 → KnowledgeGraph 节点/边。
 * 节点=实体卡；边=跨实体关系（属性边留在看板）。
 */
export function toKnowledgeGraph(model: OntologyViewModel): {
  nodes: KgNode[]
  edges: KgEdge[]
} {
  const linked = new Set<string>()
  for (const relation of model.cross_relations) {
    linked.add(relation.subject)
    linked.add(relation.object)
  }

  // 有跨实体边的实体优先；没有边时仍展示全部实体，避免「空白图」
  const entities =
    linked.size > 0
      ? model.entities.filter((entity) => linked.has(entity.concept_id))
      : model.entities

  const degree = new Map<string, number>()
  for (const relation of model.cross_relations) {
    degree.set(relation.subject, (degree.get(relation.subject) ?? 0) + 1)
    degree.set(relation.object, (degree.get(relation.object) ?? 0) + 1)
  }

  const nodes: KgNode[] = entities.map((entity) => ({
    id: entity.concept_id,
    name: entity.label,
    color: colorFor(entity.concept_id),
    type_key: entity.attributes.length > 0 ? "Entity" : "Concept",
    type_label: entity.attributes.length > 0 ? "实体" : "概念",
    degree: degree.get(entity.concept_id) ?? entity.field_ids.length,
    shape: entity.attributes.length > 0 ? "circle" : "square",
    names: [
      { name: entity.label, sources: entity.field_ids.length || 1 },
      ...entity.attributes.slice(0, 8).map((attr) => ({
        name: attr.label,
        sources: attr.field_ids.length || 1,
      })),
    ],
    disambiguator: entity.rules.length
      ? `规则 ${entity.rules.length}`
      : entity.attributes.length
        ? `${entity.attributes.length} 属性`
        : null,
  }))

  const nodeIds = new Set(nodes.map((node) => node.id))
  const edges: KgEdge[] = model.cross_relations
    .filter((relation) => nodeIds.has(relation.subject) && nodeIds.has(relation.object))
    .map((relation) => ({
      id: relation.id,
      source: relation.subject,
      target: relation.object,
      label: relation.predicate,
      predicate: relation.predicate,
    }))

  return { nodes, edges }
}

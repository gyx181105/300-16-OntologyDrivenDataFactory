/** 从整表本体草案推导看板 / 关系图视图模型（纯前端，不改后端契约）。 */

export type Concept = {
  concept_id: string
  label: string
  description: string
}

export type Mapping = {
  field_id: string
  concept_id: string | null
  description: string
}

export type Relation = {
  subject: string
  predicate: string
  object: string
}

export type Rule = {
  concept_id: string
  description: string
}

export type Field = {
  field_id: string
  name: string
  physical_type: string
  examples?: (string | number | boolean)[]
}

export type OntologyDraftLike = {
  concepts: Concept[]
  mappings: Mapping[]
  relations: Relation[]
  rules: Rule[]
}

const ATTRIBUTE_PREDICATES = new Set([
  "包含属性",
  "具有",
  "含有",
  "拥有",
  "has",
  "has_attribute",
  "has attribute",
  "contains",
  "includes",
])

function isAttributePredicate(predicate: string): boolean {
  const normalized = predicate.trim().toLowerCase()
  if (ATTRIBUTE_PREDICATES.has(predicate.trim()) || ATTRIBUTE_PREDICATES.has(normalized)) {
    return true
  }
  return /包含属性|具有属性|含有属性|has\s*attribute/.test(normalized)
}

export type EntityAttribute = {
  concept_id: string
  label: string
  description: string
  field_ids: string[]
}

export type EntityCard = {
  concept_id: string
  label: string
  description: string
  attributes: EntityAttribute[]
  field_ids: string[]
  rules: Rule[]
  cross_relation_count: number
}

export type CrossRelation = {
  id: string
  subject: string
  predicate: string
  object: string
  subject_label: string
  object_label: string
}

export type OntologyViewModel = {
  entities: EntityCard[]
  cross_relations: CrossRelation[]
  attribute_relation_count: number
  orphan_concept_ids: string[]
  concept_by_id: Record<string, Concept>
  fields_by_concept: Record<string, string[]>
}

export function buildOntologyViewModel(
  draft: OntologyDraftLike,
  fields: Field[] = [],
): OntologyViewModel {
  const conceptById: Record<string, Concept> = Object.fromEntries(
    draft.concepts.map((c) => [c.concept_id, c]),
  )

  const attributeParents = new Map<string, string>() // attr -> entity
  const attributesByEntity = new Map<string, Set<string>>()
  let attributeRelationCount = 0
  const crossRelations: CrossRelation[] = []

  draft.relations.forEach((relation, index) => {
    if (!conceptById[relation.subject] || !conceptById[relation.object]) return
    if (isAttributePredicate(relation.predicate)) {
      attributeRelationCount += 1
      // 若属性已被其他实体认领，保留首次归属，避免双挂
      if (!attributeParents.has(relation.object)) {
        attributeParents.set(relation.object, relation.subject)
        const set = attributesByEntity.get(relation.subject) ?? new Set<string>()
        set.add(relation.object)
        attributesByEntity.set(relation.subject, set)
      }
      return
    }
    crossRelations.push({
      id: `rel-${index}-${relation.subject}-${relation.object}`,
      subject: relation.subject,
      predicate: relation.predicate,
      object: relation.object,
      subject_label: conceptById[relation.subject]?.label ?? relation.subject,
      object_label: conceptById[relation.object]?.label ?? relation.object,
    })
  })

  const fieldsByConcept = new Map<string, string[]>()
  for (const mapping of draft.mappings) {
    if (!mapping.concept_id) continue
    const list = fieldsByConcept.get(mapping.concept_id) ?? []
    list.push(mapping.field_id)
    fieldsByConcept.set(mapping.concept_id, list)
  }
  // fields 参数预留：后续可按 field 元数据 enrich；当前以 mapping 为准
  void fields

  const entityIds = new Set<string>()
  for (const subject of attributesByEntity.keys()) entityIds.add(subject)
  for (const relation of crossRelations) {
    entityIds.add(relation.subject)
    entityIds.add(relation.object)
  }

  const orphanConceptIds: string[] = []
  for (const concept of draft.concepts) {
    if (attributeParents.has(concept.concept_id)) continue
    if (entityIds.has(concept.concept_id)) continue
    orphanConceptIds.push(concept.concept_id)
    entityIds.add(concept.concept_id)
  }

  const rulesByConcept = new Map<string, Rule[]>()
  for (const rule of draft.rules) {
    const list = rulesByConcept.get(rule.concept_id) ?? []
    list.push(rule)
    rulesByConcept.set(rule.concept_id, list)
  }

  const crossCountByConcept = new Map<string, number>()
  for (const relation of crossRelations) {
    crossCountByConcept.set(relation.subject, (crossCountByConcept.get(relation.subject) ?? 0) + 1)
    crossCountByConcept.set(relation.object, (crossCountByConcept.get(relation.object) ?? 0) + 1)
  }

  const entities: EntityCard[] = [...entityIds]
    .map((conceptId) => {
      const concept = conceptById[conceptId]
      if (!concept) return null
      const attrIds = [...(attributesByEntity.get(conceptId) ?? [])]
      const attributes: EntityAttribute[] = attrIds
        .map((attrId) => {
          const attr = conceptById[attrId]
          if (!attr) return null
          return {
            concept_id: attr.concept_id,
            label: attr.label,
            description: attr.description,
            field_ids: fieldsByConcept.get(attrId) ?? [],
          }
        })
        .filter((item): item is EntityAttribute => item !== null)

      const ownFields = fieldsByConcept.get(conceptId) ?? []
      const fieldIds = [...new Set([...ownFields, ...attributes.flatMap((a) => a.field_ids)])]

      // 规则：挂在实体上，或挂在其实例属性上的规则也汇总到实体卡
      const rules = [
        ...(rulesByConcept.get(conceptId) ?? []),
        ...attrIds.flatMap((attrId) => rulesByConcept.get(attrId) ?? []),
      ]

      return {
        concept_id: conceptId,
        label: concept.label,
        description: concept.description,
        attributes,
        field_ids: fieldIds,
        rules,
        cross_relation_count: crossCountByConcept.get(conceptId) ?? 0,
      }
    })
    .filter((item): item is EntityCard => item !== null)
    .sort((a, b) => {
      const score = (e: EntityCard) => e.attributes.length * 10 + e.field_ids.length + e.cross_relation_count
      return score(b) - score(a) || a.label.localeCompare(b.label, "zh")
    })

  return {
    entities,
    cross_relations: crossRelations,
    attribute_relation_count: attributeRelationCount,
    orphan_concept_ids: orphanConceptIds,
    concept_by_id: conceptById,
    fields_by_concept: Object.fromEntries(fieldsByConcept),
  }
}

/** 选中概念集合对应的字段 id（实体选中含其属性字段；仅属性则收窄）。 */
export function fieldIdsForSelection(
  model: OntologyViewModel,
  selectedConceptIds: ReadonlySet<string>,
): Set<string> | null {
  if (selectedConceptIds.size === 0) return null
  const ids = new Set<string>()
  for (const entity of model.entities) {
    if (selectedConceptIds.has(entity.concept_id)) {
      for (const fieldId of entity.field_ids) ids.add(fieldId)
      continue
    }
    for (const attr of entity.attributes) {
      if (!selectedConceptIds.has(attr.concept_id)) continue
      for (const fieldId of attr.field_ids) ids.add(fieldId)
    }
  }
  for (const conceptId of selectedConceptIds) {
    for (const fieldId of model.fields_by_concept[conceptId] ?? []) ids.add(fieldId)
  }
  return ids
}

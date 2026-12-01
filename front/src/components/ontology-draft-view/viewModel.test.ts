import { describe, expect, it } from "vitest"
import {
  buildOntologyViewModel,
  fieldIdsForSelection,
  type OntologyDraftLike,
} from "./viewModel"

const draft: OntologyDraftLike = {
  concepts: [
    { concept_id: "patient", label: "患者", description: "患者主体" },
    { concept_id: "gender", label: "性别", description: "性别属性" },
    { concept_id: "visit", label: "就诊", description: "就诊记录" },
    { concept_id: "visit_id", label: "就诊标识", description: "关联键" },
    { concept_id: "orphan", label: "孤立概念", description: "无关系" },
  ],
  mappings: [
    { field_id: "f_gender", concept_id: "gender", description: "性别字段" },
    { field_id: "f_patient", concept_id: "patient", description: "患者字段" },
    { field_id: "f_visit", concept_id: "visit_id", description: "就诊号" },
    { field_id: "f_orphan", concept_id: "orphan", description: "孤立字段" },
  ],
  relations: [
    { subject: "patient", predicate: "包含属性", object: "gender" },
    { subject: "visit", predicate: "包含属性", object: "visit_id" },
    { subject: "patient", predicate: "关联就诊", object: "visit" },
  ],
  rules: [
    { concept_id: "gender", description: "性别仅允许男女" },
    { concept_id: "patient", description: "患者必须有标识" },
  ],
}

describe("buildOntologyViewModel", () => {
  it("folds attribute relations into entity cards", () => {
    const model = buildOntologyViewModel(draft)
    const patient = model.entities.find((e) => e.concept_id === "patient")
    expect(patient).toBeTruthy()
    expect(patient!.attributes.map((a) => a.concept_id)).toContain("gender")
    expect(patient!.field_ids).toEqual(expect.arrayContaining(["f_gender", "f_patient"]))
    expect(patient!.rules.map((r) => r.description)).toEqual(
      expect.arrayContaining(["性别仅允许男女", "患者必须有标识"]),
    )
    expect(model.attribute_relation_count).toBe(2)
    expect(model.cross_relations).toHaveLength(1)
    expect(model.cross_relations[0]?.predicate).toBe("关联就诊")
  })

  it("keeps orphan concepts as entity cards", () => {
    const model = buildOntologyViewModel(draft)
    expect(model.orphan_concept_ids).toContain("orphan")
    expect(model.entities.some((e) => e.concept_id === "orphan")).toBe(true)
  })

  it("filters field ids for entity vs attribute selection", () => {
    const model = buildOntologyViewModel(draft)
    const asEntity = fieldIdsForSelection(model, new Set(["patient"]))
    expect([...asEntity!].sort()).toEqual(["f_gender", "f_patient"])

    const asAttr = fieldIdsForSelection(model, new Set(["gender"]))
    expect([...asAttr!]).toEqual(["f_gender"])

    expect(fieldIdsForSelection(model, new Set())).toBeNull()
  })
})

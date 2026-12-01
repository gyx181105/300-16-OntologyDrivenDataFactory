import { describe, expect, it } from "vitest"
import { buildOntologyViewModel } from "./viewModel"
import { toKnowledgeGraph } from "./toKnowledgeGraph"

describe("toKnowledgeGraph", () => {
  it("maps entities and cross relations into Kg nodes/edges", () => {
    const model = buildOntologyViewModel({
      concepts: [
        { concept_id: "patient", label: "患者", description: "d" },
        { concept_id: "gender", label: "性别", description: "d" },
        { concept_id: "visit", label: "就诊", description: "d" },
      ],
      mappings: [
        { field_id: "f1", concept_id: "gender", description: "d" },
        { field_id: "f2", concept_id: "patient", description: "d" },
        { field_id: "f3", concept_id: "visit", description: "d" },
      ],
      relations: [
        { subject: "patient", predicate: "包含属性", object: "gender" },
        { subject: "patient", predicate: "关联就诊", object: "visit" },
      ],
      rules: [],
    })
    const { nodes, edges } = toKnowledgeGraph(model)
    expect(nodes.map((n) => n.id).sort()).toEqual(["patient", "visit"])
    expect(edges).toHaveLength(1)
    expect(edges[0]?.label).toBe("关联就诊")
    expect(nodes.find((n) => n.id === "patient")?.names?.some((n) => n.name === "性别")).toBe(true)
  })
})

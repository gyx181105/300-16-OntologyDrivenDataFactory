import type { Field, OntologyDraftLike } from "./viewModel"

/** 预览用小草案（临床示意，非真实规范）。 */
export const demoDraft: OntologyDraftLike = {
  concepts: [
    { concept_id: "patient", label: "患者", description: "患者主体" },
    { concept_id: "gender", label: "性别", description: "生理性别" },
    { concept_id: "visit", label: "就诊", description: "一次就诊过程" },
    { concept_id: "visit_id", label: "就诊标识", description: "关联键" },
    { concept_id: "surgery", label: "手术记录", description: "手术过程" },
    { concept_id: "allergy_flag", label: "过敏史标志", description: "是否有过敏史" },
    { concept_id: "allergen", label: "过敏源", description: "具体过敏原" },
  ],
  mappings: [
    { field_id: "f_patient", concept_id: "patient", description: "患者主键" },
    { field_id: "f_gender", concept_id: "gender", description: "性别字段" },
    { field_id: "f_visit", concept_id: "visit_id", description: "就诊号" },
    { field_id: "f_surgery", concept_id: "surgery", description: "手术记录标识" },
    { field_id: "f_allergy_flag", concept_id: "allergy_flag", description: "过敏史有无" },
    { field_id: "f_allergen", concept_id: "allergen", description: "过敏原名称" },
  ],
  relations: [
    { subject: "patient", predicate: "包含属性", object: "gender" },
    { subject: "visit", predicate: "包含属性", object: "visit_id" },
    { subject: "patient", predicate: "关联就诊", object: "visit" },
    { subject: "visit", predicate: "包含手术", object: "surgery" },
    { subject: "patient", predicate: "包含属性", object: "allergy_flag" },
    { subject: "patient", predicate: "包含属性", object: "allergen" },
  ],
  rules: [
    {
      concept_id: "allergen",
      description: "过敏史标志为否时过敏源为 NA；为是时需给出具体过敏源。",
    },
  ],
}

export const demoFields: Field[] = [
  { field_id: "f_patient", name: "patient_sn", physical_type: "string", examples: ["P001", "P002"] },
  { field_id: "f_gender", name: "baseline_gender", physical_type: "string", examples: ["男", "女"] },
  { field_id: "f_visit", name: "visit_id", physical_type: "string", examples: ["V100", "V101"] },
  { field_id: "f_surgery", name: "surgery_id", physical_type: "string", examples: ["S9"] },
  {
    field_id: "f_allergy_flag",
    name: "allergy_history",
    physical_type: "string",
    examples: ["是", "否"],
  },
  {
    field_id: "f_allergen",
    name: "allergen",
    physical_type: "string",
    examples: ["青霉素", "NA"],
  },
]

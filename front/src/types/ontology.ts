export interface Concept {
  concept_id: string
  label: string
  aliases: string[]
  semantic_type: string
  physical_types: string[]
  unit: string | null
}

export interface OntologySnapshot {
  ontology_id: string
  version: string
  concepts: Concept[]
}

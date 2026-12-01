export type GirPolicySeed = {
  ontology_id: string
  ontology_version: string
  policy_version: string
  promoted_fields?: number
  policies: {
    concept_id: string
    normalize: "trim" | "lower" | "upper" | null
    cast: "string" | "integer" | "decimal" | "date" | null
    required: boolean
    redact: boolean
  }[]
}

/** 字段映射表（审核对照）最小契约。 */

export type MappingStatus = "pending" | "confirmed" | "rejected"

export type TemporalRole = "none" | "anchor" | "timed"

export type TemporalPhase =
  | "baseline"
  | "preoperative"
  | "postoperative"
  | "followup"

export interface MappingConcept {
  id: string
  label: string
}

export interface MappingRow {
  field_id: string
  /** 原始字段名 */
  name: string
  physical_type: string
  examples?: (string | number | boolean)[]
  /** 业务名称（属性可读名） */
  business_name: string
  /** 所属概念 id */
  concept_id: string | null
  /** 语义定义 */
  description: string
  status: MappingStatus
  temporal_role: TemporalRole
  phase: TemporalPhase | null
  time_ref: string | null
}

export interface OntologyFieldMappingChange {
  field_id: string
  patch: Partial<
    Pick<
      MappingRow,
      | "business_name"
      | "concept_id"
      | "description"
      | "status"
      | "temporal_role"
      | "phase"
      | "time_ref"
    >
  >
}

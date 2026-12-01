/** 底座公用：数据资产详情契约（列表摘要 + 结构） */

export type AssetSchemaField = {
  name: string
  type: string
  nullable: boolean
}

export type AssetManifest = {
  version: number
  rows: number
  sha256: string
  source_dataset_id: string
  ontology_id: string
  ontology_version: string
  policy_version: string
  output_hash?: string
  schema: AssetSchemaField[]
}

/** 资产详情接口返回的结构血缘（与治理结果 lineage 一致） */
export type AssetLineage = {
  ontology_id: string
  ontology_version: string
  policy_version: string
  input_hash: string
  execution_hash: string
  output_hash: string
  quarantine_hash: string
  fields: { field_id: string; physical_name: string; input_type: string; output_type: string }[]
  nodes: {
    node_id: string
    field_id: string
    concept_id: string
    operator: string
    failed_count: number
  }[]
}

export type AssetSummary = {
  id: string
  name: string
  job_id: string
  created_at: string
  manifest: AssetManifest
}

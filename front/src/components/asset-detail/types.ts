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
  schema: AssetSchemaField[]
}

export type AssetSummary = {
  id: string
  name: string
  job_id: string
  created_at: string
  manifest: AssetManifest
}

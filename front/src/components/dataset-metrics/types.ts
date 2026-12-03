/** Shared contracts for Dataset Metrics Engine snapshots. */

export type MetricsAvailability<T> = {
  available: boolean
  reason: string | null
  metrics: T | null
}

export type QualityCheck = {
  id: string
  label: string
  value: number | null
  status: "ok" | "warn" | "unconfigured" | string
}

export type MetricsSnapshot = {
  version: string
  engine: string
  mode: string
  overview: {
    source_records: number
    valid_samples: number
    unique_entities: number
    feature_count: number
    excluded: Record<string, number>
    excluded_total: number
    duplicate_entities: number
    conversion_rate: number
    completeness: number
    split_counts: Record<string, number>
    train_percent: number
    clinical_documents: number | null
    file_size_bytes: number | null
  }
  quality: {
    ontology_mapping_coverage: number
    field_completeness: number
    type_validity_rate: number
    entity_split_isolation: number
    clinical_text_coverage: number | null
    checks: QualityCheck[]
  }
  funnel: { stage: string; label: string; count: number }[]
  feature_distribution: {
    field_id: string
    label: string
    kind: string
    observed: number
    missing: number
    missing_rate: number
    stats?: Record<string, number> | null
    histogram?: { bin_start: number; bin_end: number; count: number }[]
    categories?: { value: string; count: number }[]
    cardinality?: number
    length_stats?: Record<string, number>
    requested_field_id?: string | null
    resolved_from_fallback?: boolean
  }
  missing_matrix: {
    entity_ids: string[]
    features: { field_id: string; label: string }[]
    grid: number[][]
    sampled_rows: number
    sampled_cols: number
    note: string
  }
  missing_rank: { feature: string; label: string; rate: number; missing: number }[]
  correlation?: {
    features: { id: string; label: string }[]
    matrix: number[][]
    top_pairs: { a: string; b: string; corr: number }[]
    note?: string
  }
  pca?: {
    points: { x: number; y: number; split: string }[]
    explained_variance: number[]
    features_used?: string[]
    note?: string
  }
  observation_completeness?: { mean: number; bins: { label: string; count: number }[] }
  field_density?: {
    thresholds: { dense: number; mid: number }
    bands: { id: string; label: string; count: number; mean_fill: number }[]
    features: {
      feature: string
      label: string
      fill_rate: number
      missing_rate: number
      band: "dense" | "mid" | "sparse" | string
    }[]
    note?: string
  }
  role_counts?: { role: string; count: number }[]
  importance_proxy?: {
    method: string
    items: { feature: string; label: string; score: number }[]
    note?: string
  }
  label: MetricsAvailability<{
    coverage: number
    known_samples: number
    unknown_samples: number
    class_counts: { value: string; count: number }[]
    by_split: Record<string, { value: string; count: number }[]>
    note?: string
  }>
  clinical_text: MetricsAvailability<Record<string, unknown>>
  temporal: MetricsAvailability<Record<string, unknown>>
  multimodal: MetricsAvailability<Record<string, unknown>>
  embedding_space: MetricsAvailability<Record<string, unknown>>
  safety: {
    identity_like_fields: { field_id: string; label: string; risk: string }[]
    identity_risk_count: number
    note?: string
  }
  feature_catalog: {
    field_id: string
    label: string
    name?: string
    kind: string
    training_role: string
  }[]
  notes?: string[]
}

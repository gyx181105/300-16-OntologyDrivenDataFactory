export interface FieldMetadata { id: string; ordinal: number; physical_name: string; physical_type: string; description: string | null; nullable: boolean | null }
export interface FieldProfile { ordinal: number; name: string; inferred_type: string; type_confidence: number; statistics: { sample_count: number; null_count: number; distinct_count: number; null_ratio: number; min_length: number | null; max_length: number | null; numeric_mean: number | null }; patterns: Record<string, number> }
export interface DatasetProfile { sampled_rows: number; truncated: boolean; fields: FieldProfile[] }

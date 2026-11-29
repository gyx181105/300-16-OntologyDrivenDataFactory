export interface SemanticCandidate { kind: string; score: number; evidence: Record<string, number> }
export interface SemanticResult { ordinal: number; name: string; kind: string; candidates: SemanticCandidate[]; review_required: boolean; reason: string; type_system_version: string }
export interface SemanticResponse { sampled_rows: number; truncated: boolean; fields: SemanticResult[] }
export interface FieldNode { ordinal: number; name: string; physical_type: string }
export interface FieldEdge { source: number; target: number; relation: "adjacent" | "same_normalized_name"; weight: number }
export interface FieldContextGraph { nodes: FieldNode[]; edges: FieldEdge[] }

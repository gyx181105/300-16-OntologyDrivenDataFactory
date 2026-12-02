export interface FieldNode {
  ordinal: number
  name: string
  physical_type: string
}
export interface FieldEdge {
  source: number
  target: number
  relation: "adjacent" | "same_normalized_name"
  weight: number
}
export interface FieldContextGraph {
  nodes: FieldNode[]
  edges: FieldEdge[]
}

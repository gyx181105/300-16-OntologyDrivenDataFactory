export interface Concept { concept_id:string; label:string; aliases:string[]; semantic_type:string; physical_types:string[]; unit:string|null }
export interface OntologySnapshot { ontology_id:string; version:string; concepts:Concept[] }
export interface MappingCandidate { concept_id:string; score:number; evidence:Record<string,number>; violations:string[] }
export interface SIRField { schema_version:string; field_id:string; source_id:string; table_id:string; ordinal:number; physical_name:string; physical_type:string; semantic_type:string; concept_candidates:MappingCandidate[]; proposed_concept_id:string|null; status:string; review_required:boolean; provenance:{snapshot_id:string;profile_ref:string;ontology_id:string;ontology_version:string;algorithm_version:string;type_system_version:string} }
export interface AlignmentResponse { ontology_id:string; ontology_version:string; sampled_rows:number; truncated:boolean; fields:SIRField[] }

export interface FieldPolicy { trim:boolean; required:boolean }
export type Policies = Record<string,FieldPolicy>
export type Operator = {op:"NORMALIZE";field:string;mode:"trim"} | {op:"VALIDATE";field:string;check:"not_null"|"non_blank"}
export interface GIRRule {rule_id:string;field_id:string;concept_id:string;operator:Operator;reason:string}
export interface GIRPlan {schema_version:string;plan_id:string;version:number;input_snapshot:string;ontology_id:string;ontology_version:string;mapping_revision:string;source_id:string;table_id:string;rules:GIRRule[]}
export interface PlanPreview {plan:GIRPlan;plan_hash:string;input_hash:string;status:"review_required";execution_enabled:false}

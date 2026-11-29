import type { SIRField } from "@/types/ontology"
import { MappingCandidatePanel } from "./MappingCandidatePanel"
export function SIRInspector({field}:{field:SIRField|null}){
 if(!field)return <p className="text-sm text-muted-foreground">选择字段查看 SIR。</p>
 return <div className="space-y-4 text-sm"><h2 className="break-all font-semibold">{field.physical_name}</h2><p>语义类型：{field.semantic_type}</p><p>映射状态：{field.status}</p><p className="break-all">建议概念：{field.proposed_concept_id??"—"}</p><p>审核要求：{field.review_required?"待审核":"无需审核"}</p><MappingCandidatePanel field={field}/><details><summary>完整 SIR 与来源</summary><pre className="mt-2 whitespace-pre-wrap break-all text-xs">{JSON.stringify(field,null,2)}</pre></details></div>
}

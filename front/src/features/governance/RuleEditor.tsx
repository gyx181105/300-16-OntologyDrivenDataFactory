import type { SIRField } from "@/types/ontology"
import type { Policies } from "@/types/gir"
import { operators } from "./operators"
export function RuleEditor({fields,policies,onChange,disabled}:{fields:SIRField[];policies:Policies;onChange:(p:Policies)=>void;disabled:boolean}){
 const eligible=fields.filter(f=>f.status==="proposed"&&f.proposed_concept_id)
 return <div className="space-y-2"><p className="text-xs text-muted-foreground">仅显示有建议映射的字段；规则必须显式选择。</p><div className="max-h-80 overflow-auto rounded border">{eligible.map(f=><div key={f.field_id} className="flex flex-wrap items-center gap-4 border-b p-2 text-sm"><span className="min-w-40 break-all">{f.physical_name}</span>{operators.map(o=><label key={o.id} className="flex items-center gap-1"><input type="checkbox" disabled={disabled||(o.id==="trim"&&f.physical_type!=="string")} checked={policies[f.field_id]?.[o.id]??false} onChange={e=>{const next={...policies};const policy={...(next[f.field_id]??{trim:false,required:false}),[o.id]:e.target.checked};if(policy.trim||policy.required)next[f.field_id]=policy;else delete next[f.field_id];onChange(next)}}/>{o.label}</label>)}</div>)}{!eligible.length&&<p className="p-3 text-sm">无可用映射字段</p>}</div></div>
}

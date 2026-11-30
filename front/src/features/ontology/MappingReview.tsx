import { useState } from "react"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { useAuth } from "@/features/auth/AuthGate"
import type { SIRField, OntologySnapshot } from "@/types/ontology"
type Feedback = {feedback_id:string;field_name:string;decision:string;concept_id:string|null;reviewer_id:string}
export function MappingReview({projectId,datasetId,field,snapshot}:{projectId:string;datasetId:string;field:SIRField;snapshot:OntologySnapshot}){
 const user=useAuth()
 const [concept,setConcept]=useState(field.proposed_concept_id??"")
 const [history,setHistory]=useState<Feedback[]>([])
 const [hint,setHint]=useState<{concept_id:string;support:number}|null>(null)
 const [busy,setBusy]=useState(false)
 const [message,setMessage]=useState("")
 const path="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/feedback"
 async function refresh(){try{setHistory((await apiClient.get<Feedback[]>(path)).data)}catch{setMessage("反馈读取失败")}}
 async function submit(decision:"accept"|"correct"|"reject"){setBusy(true);setMessage("");try{await apiClient.post(path,{field_id:field.field_id,decision,concept_id:decision==="reject"?null:decision==="accept"?field.proposed_concept_id:concept,ontology_version:snapshot.version},{timeout:120000});setMessage("审核反馈已保存");await refresh()}catch{setMessage("保存失败，请检查权限、本体版本及物理类型约束")}finally{setBusy(false)}}
 async function recall(){setBusy(true);setMessage("");try{const r=await apiClient.get<Record<string,{concept_id:string;support:number}>>(path.replace(/feedback$/,"mapping-memory"),{timeout:120000});const h=r.data[field.field_id];setHint(h??null);if(h){setConcept(h.concept_id);setMessage("已载入历史建议，请人工确认")}else setMessage("暂无一致的历史建议")}catch{setMessage("历史建议读取失败")}finally{setBusy(false)}}
 async function download(){try{const r=await apiClient.get<Blob>(path.replace(/feedback$/,"training-labels"),{responseType:"blob"});const url=URL.createObjectURL(r.data);const a=document.createElement("a");a.href=url;a.download="training-labels.jsonl";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}catch{setMessage("训练标签导出失败")}}
 const allowed=user?.role==="admin"||user?.role==="reviewer"
 return <section className="mt-4 space-y-3 border-t pt-4"><h3 className="font-medium">人工映射审核</h3><select className="w-full rounded border bg-background p-2 text-sm" value={concept} onChange={e=>setConcept(e.target.value)}><option value="">选择概念</option>{snapshot.concepts.filter(c=>!c.physical_types.length||c.physical_types.includes(field.physical_type)).map(c=><option key={c.concept_id} value={c.concept_id}>{c.label}</option>)}</select><div className="flex flex-wrap gap-2"><Button size="sm" disabled={!allowed||busy||!field.proposed_concept_id} onClick={()=>void submit("accept")}>接受</Button><Button size="sm" disabled={!allowed||busy||!concept} onClick={()=>void submit("correct")}>修正</Button><Button size="sm" variant="outline" disabled={!allowed||busy} onClick={()=>void submit("reject")}>拒绝</Button></div><Button size="sm" variant="outline" onClick={()=>void refresh()}>反馈历史</Button><Button size="sm" variant="outline" disabled={busy} onClick={()=>void recall()}>历史建议</Button><Button size="sm" variant="outline" disabled={!allowed} onClick={()=>void download()}>导出训练标签</Button>{hint&&<p className="text-xs">历史概念：{hint.concept_id} · {hint.support} 条一致审核</p>}{message&&<p role="status" className="text-xs">{message}</p>}<p className="text-xs text-muted-foreground">反馈仅记录审核经验，不自动修改治理计划。</p>{history.filter(h=>h.field_name===field.physical_name).map(h=><p key={h.feedback_id} className="text-xs">{h.decision} · {h.concept_id??"无映射"}</p>)}</section>
}

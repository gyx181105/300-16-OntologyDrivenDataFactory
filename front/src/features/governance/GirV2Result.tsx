import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { ErrorState } from "@/components/common/ErrorState"

type Report={quality:{total_rows:number;passed_rows:number;rejected_rows:number;pass_ratio:number|null;rules:{node_id:string;failed_rows:number;failure_ratio:number|null}[]};lineage:{ontology_id:string;ontology_version:string;policy_version:string;output_hash:string;fields:{field_id:string;physical_name:string;input_type:string;output_type:string}[];nodes:{node_id:string;field_id:string;concept_id:string;operator:string;review_id:string;failed_count:number}[]}}
export function GirV2Result({base,jobId}:{base:string;jobId:string}){
 const q=useQuery({queryKey:["gir-v2-result",base,jobId],queryFn:async()=> (await apiClient.get<Report>(base+"/gir-v2/jobs/"+encodeURIComponent(jobId)+"/result")).data})
 if(q.isError)return <ErrorState error={q.error} onRetry={()=>void q.refetch()}/>
 if(!q.data)return <p className="text-sm text-muted-foreground">加载治理结果…</p>
 const {quality,lineage}=q.data
 const percent=quality.pass_ratio===null?null:quality.pass_ratio*100
 return <section className="space-y-4 border-t pt-4">
 <h2 className="font-medium">治理质量报告</h2>
 <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[["原始记录",quality.total_rows],["合格记录",quality.passed_rows],["隔离记录",quality.rejected_rows],["通过率",percent===null?"—":percent.toFixed(2)+"%"]].map(([label,value])=><div key={label} className="border rounded-md p-3"><p className="text-xs text-muted-foreground">{label}</p><p className="text-2xl tabular-nums">{value}</p></div>)}</div>
 {percent!==null&&<div className="h-2 rounded-full bg-amber-500 overflow-hidden"><div className="h-full bg-emerald-600" style={{width:percent+"%"}}/></div>}
 <p className="text-xs text-muted-foreground">通过率仅代表已配置规则的通过情况，不代表数据准确率。</p>
 <h3 className="text-sm font-medium">算子失败统计</h3>
 {quality.rules.map(r=><div key={r.node_id} className="grid grid-cols-[80px_1fr_60px] gap-3 items-center text-xs"><span>{r.node_id}</span><div className="h-2 bg-muted rounded"><div className="h-full bg-amber-500 rounded" style={{width:(r.failure_ratio??0)*100+"%"}}/></div><span className="text-right tabular-nums">{r.failed_rows}</span></div>)}
 <h3 className="text-sm font-medium">字段与算子血缘</h3>
 <p className="text-xs text-muted-foreground">{lineage.ontology_id} / {lineage.ontology_version} · 策略 {lineage.policy_version}</p>
 <div className="overflow-auto max-h-96"><table className="w-full text-left text-xs"><thead><tr>{["字段","类型转换","概念","算子","审核来源"].map(t=><th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{lineage.nodes.map(n=>{const f=lineage.fields.find(f=>f.field_id===n.field_id);return <tr key={n.node_id} className="border-t"><td className="p-2">{f?.physical_name??n.field_id}</td><td className="p-2">{f?.input_type} → {f?.output_type}</td><td className="p-2">{n.concept_id}</td><td className="p-2">{n.operator}</td><td className="p-2 break-all">{n.review_id}</td></tr>})}</tbody></table></div>
 <p className="text-xs break-all text-muted-foreground">输出摘要：{lineage.output_hash}</p>
 </section>
}

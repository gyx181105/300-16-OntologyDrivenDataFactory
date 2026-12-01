import {useState} from "react"
import {useQuery} from "@tanstack/react-query"
import {Link, useLocation} from "react-router-dom"
import {ReactFlow,Background,Controls,type Node,type Edge} from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import {WorkspaceLayout} from "@/layouts/WorkspaceLayout"
import {DatasetSelector} from "@/features/metadata/DatasetSelector"
import {apiClient} from "@/api/client"
import {Button} from "@/components/ui/button"
type Lineage={snapshot_id:string;ontology_id:string;ontology_version:string;policy_version:string;input_hash:string;output_hash:string;quarantine_hash:string;execution_hash:string;fields:{field_id:string;physical_name:string;input_type:string;output_type:string}[];nodes:{node_id:string;field_id:string;concept_id:string;review_id:string|null;operator:string;depends_on:string[];failed_count:number}[]}
function Inspector({projectId,datasetId}:{projectId:string;datasetId:string}){
 const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/gir-v2"
 const location=useLocation()
 const handedOff=typeof (location.state as {jobId?:string}|null)?.jobId==="string"
  ?(location.state as {jobId:string}).jobId:""
 const jobs=useQuery({queryKey:["lineage-jobs",base],queryFn:async()=>(await apiClient.get<{id:string;status:string}[]>(base+"/jobs")).data})
 const [job,setJob]=useState(handedOff)
 const completed=jobs.data?.filter(j=>j.status==="validated")??[]
 const active=
  completed.find(j=>j.id===job)?.id
  ?? completed.find(j=>j.id===handedOff)?.id
  ?? completed[0]?.id
  ?? ""
 const result=useQuery({queryKey:["lineage-result",base,active],enabled:!!active,queryFn:async()=>(await apiClient.get<{lineage:Lineage}>(base+"/jobs/"+encodeURIComponent(active)+"/result")).data})
 return <div className="space-y-4"><div className="flex flex-wrap items-center gap-3"><label className="text-sm">已完成治理任务</label><select className="border rounded-md bg-background p-2 text-sm" value={active} onChange={e=>setJob(e.target.value)}><option value="">请选择</option>{completed.map(j=><option key={j.id} value={j.id}>{j.id}</option>)}</select><Button variant="outline" onClick={()=>void jobs.refetch()}>刷新</Button></div>
 {jobs.isError?<p role="alert" className="text-destructive text-sm">{jobs.error.message}</p>:jobs.isPending?<p>加载任务…</p>:!active?<div className="border rounded-lg p-6 space-y-2"><h2 className="font-medium">尚无已完成治理任务</h2><p className="text-sm text-muted-foreground">执行治理后自动生成结构血缘。</p><Link className="underline text-sm" to="/gir-v2">前往治理编译器 →</Link></div>:result.isError?<div><p role="alert">{result.error.message}</p><Button onClick={()=>void result.refetch()}>重试</Button></div>:result.data?<Graph key={active} lineage={result.data.lineage}/>:<p>加载血缘…</p>}</div>
}
function Graph({lineage:l}:{lineage:Lineage}){
 const [mode,setMode]=useState("dataset")
 const [search,setSearch]=useState("")
 const [field,setField]=useState("")
 const [detail,setDetail]=useState("")
 const matches=l.fields.filter(f=>(f.physical_name+" "+f.field_id).toLowerCase().includes(search.toLowerCase()))
 const f=matches.find(f=>f.field_id===field)??matches[0]
 const ops=l.nodes.filter(n=>n.field_id===f?.field_id)
 const nodes:Node[]=[];const edges:Edge[]=[]
 const add=(id:string,label:string,x:number,y:number)=>nodes.push({id,data:{label},position:{x,y},draggable:false,style:{background:"var(--card)",color:"var(--foreground)",border:"1px solid var(--border)",width:180,fontSize:12}})
 const link=(source:string,target:string)=>edges.push({id:source+"-"+target,source,target})
 if(mode==="dataset"){add("input","输入快照",0,80);add("run","治理执行",240,80);add("output","合格产物",480,0);add("quarantine","隔离产物",480,160);link("input","run");link("run","output");link("run","quarantine")}
 else if(f){add("input",f.physical_name+" · "+f.input_type,0,0);if(mode==="field"){ops.forEach((n,i)=>{add(n.node_id,n.operator,240*(i+1),0);if(!n.depends_on.length)link("input",n.node_id);n.depends_on.filter(d=>ops.some(o=>o.node_id===d)).forEach(d=>link(d,n.node_id))});add("output",f.physical_name+" · "+f.output_type,240*(ops.length+1),0);if(!ops.length)link("input","output");else ops.filter(n=>!ops.some(o=>o.depends_on.includes(n.node_id))).forEach(n=>link(n.node_id,"output"))}
 else {ops.forEach((n,i)=>{add("concept-"+n.node_id,n.concept_id,240,i*85);add("review-"+n.node_id,n.review_id??"无审核记录",480,i*85);add(n.node_id,n.operator,720,i*85);link("input","concept-"+n.node_id);link("concept-"+n.node_id,"review-"+n.node_id);link("review-"+n.node_id,n.node_id)})}}
 const exportJson=()=>{const url=URL.createObjectURL(new Blob([JSON.stringify(l,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="lineage.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <div className="space-y-4"><div className="grid grid-cols-3 gap-3">{[["字段",l.fields.length],["治理算子",l.nodes.length],["本体版本",l.ontology_version]].map(([k,v])=><div key={k} className="border rounded-md p-3"><p className="text-xs text-muted-foreground">{k}</p><p className="text-xl font-medium">{v}</p></div>)}</div><div className="flex flex-wrap gap-2">{[["dataset","数据集血缘"],["field","字段血缘"],["cognitive","认知血缘"]].map(([id,title])=><Button key={id} variant={mode===id?"default":"outline"} onClick={()=>{setMode(id);setDetail("")}}>{title}</Button>)}<Button variant="outline" onClick={exportJson}>导出 JSON</Button></div>
 {mode!=="dataset"&&<div className="flex flex-wrap gap-2"><input aria-label="搜索字段" className="border rounded bg-background p-2 text-sm" placeholder="搜索字段" value={search} onChange={e=>{setSearch(e.target.value);setDetail("")}}/><select className="border rounded bg-background p-2 text-sm" aria-label="选择字段" value={f?.field_id??""} onChange={e=>{setField(e.target.value);setDetail("")}}>{matches.slice(0,200).map(f=><option key={f.field_id} value={f.field_id}>{f.physical_name}</option>)}</select><span className="text-xs text-muted-foreground">匹配 {matches.length} 项，最多展示前200项，请搜索缩小范围</span></div>}
 <div className="h-[360px] border rounded-lg overflow-hidden">{nodes.length>150?<p className="p-4 text-sm">节点过多，请查看下方算子明细。</p>:nodes.length?<ReactFlow key={mode+":"+f?.field_id} nodes={nodes} edges={edges} fitView nodesConnectable={false} onNodeClick={(_,n)=>setDetail(n.id)}><Background/><Controls showInteractive={false}/></ReactFlow>:<p className="p-4 text-sm">暂无匹配血缘节点。</p>}</div>
 <section className="border rounded-lg p-4 space-y-2"><h2 className="font-medium">血缘详情</h2><p className="text-xs text-muted-foreground">本体 {l.ontology_id} / {l.ontology_version} · 策略 {l.policy_version}</p>{detail&&<p className="text-sm break-all">选中节点：{nodes.find(n=>n.id===detail)?.data.label as string}</p>}{mode!=="dataset"&&f&&<div className="overflow-auto"><table className="w-full text-xs text-left"><thead><tr>{["算子","本体概念","审核记录","失败行数"].map(t=><th key={t} className="p-2">{t}</th>)}</tr></thead><tbody>{ops.map(n=><tr key={n.node_id} className="border-t"><td className="p-2">{n.operator}</td><td className="p-2">{n.concept_id}</td><td className="p-2 break-all">{n.review_id}</td><td className="p-2">{n.failed_count}</td></tr>)}</tbody></table></div>}{[["输入快照",l.snapshot_id],["输入摘要",l.input_hash],["执行摘要",l.execution_hash],["输出摘要",l.output_hash],["隔离摘要",l.quarantine_hash]].map(([k,v])=><p key={k} className="text-xs break-all"><span className="text-muted-foreground">{k}：</span>{v}</p>)}</section><p className="text-xs text-muted-foreground">仅展示已执行任务的结构血缘与审核引用，不包含原始数据值、完整推理证据或跨数据集影响分析。</p></div>
}
export function LineagePage(){return <WorkspaceLayout title="数据血缘" description="追踪输入快照、本体映射、审核依据与治理产物"><DatasetSelector>{(projectId,datasetId)=><Inspector projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

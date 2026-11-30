import { Link } from "react-router-dom"
import { useState } from "react"
import { useQuery,useMutation } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import { Database, GitBranch } from "lucide-react"

type Asset={id:string;name:string;job_id:string;created_at:string;manifest:{version:number;rows:number;sha256:string;source_dataset_id:string;ontology_id:string;ontology_version:string;policy_version:string;schema:{name:string;type:string;nullable:boolean}[]}}
function Registry({projectId,datasetId}:{projectId:string;datasetId:string}){
 const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/gir-v2"
 const assets=useQuery({queryKey:["assets-v2",base],queryFn:async()=> (await apiClient.get<Asset[]>(base+"/assets")).data})
 const jobs=useQuery({queryKey:["asset-jobs",base],queryFn:async()=> (await apiClient.get<{id:string;status:string}[]>(base+"/jobs")).data})
 const [job,setJob]=useState("")
 const [name,setName]=useState("")
 const [selected,setSelected]=useState("")
 const asset=assets.data?.find(a=>a.id===selected)
 const [tab,setTab]=useState("schema")
 const detail=useQuery({queryKey:["asset-detail",base,selected],enabled:!!asset,queryFn:async()=>(await apiClient.get<{integrity:string;quality:{total_rows:number;passed_rows:number;rejected_rows:number;pass_ratio:number|null;rules:{node_id:string;failed_rows:number}[]};lineage:{nodes:{node_id:string;field_id:string;concept_id:string;operator:unknown;review_id:string}[]}}>(base+"/assets/"+encodeURIComponent(selected)+"/detail")).data})
 const publish=useMutation({mutationFn:async()=> (await apiClient.post<Asset>(base+"/jobs/"+encodeURIComponent(job)+"/publish",{name:name.trim()})).data,onSuccess:a=>{setSelected(a.id);setJob("");setName("");void assets.refetch()}})
 return <div className="space-y-5">
 <section className="border rounded-lg p-4 space-y-2"><h2 className="font-semibold">高质量数据资产 · 使用流程</h2><p className="text-sm text-muted-foreground">先完成智能语义审核，再编译、审批和执行治理任务，最后注册合格 Parquet 产物。注册不等于全面质量认证。</p><div className="flex gap-4 text-sm"><Link className="underline" to="/cognitive-v2">语义审核</Link><Link className="underline" to="/gir-v2">治理执行</Link><Link className="underline" to="/learning-factory">持续学习</Link></div></section><div className="grid grid-cols-3 gap-3">{[["当前目录资产",assets.data?.length],["记录总数",assets.data?.reduce((n,a)=>n+a.manifest.rows,0)],["可注册任务",jobs.data?.filter(j=>j.status==="validated"&&!assets.data?.some(a=>a.job_id===j.id)).length]].map(([k,v])=><div key={k} className="border rounded-lg p-4"><p className="text-xs text-muted-foreground">{k}</p><p className="text-2xl font-semibold tabular-nums">{v??"—"}</p></div>)}</div>
 <div className="flex items-center gap-2 text-sm"><Database size={16}/> 数据资产目录 <span className="text-muted-foreground">/ Parquet</span></div>
 {assets.isError&&<ErrorState error={assets.error} onRetry={()=>void assets.refetch()}/>}
 {jobs.isError&&<ErrorState error={jobs.error} onRetry={()=>void jobs.refetch()}/>}
 <section className="border rounded-md p-4 space-y-3"><h2 className="font-medium">注册治理产物</h2><p className="text-xs text-muted-foreground">仅管理员可注册已完成治理的合格产物，不包含隔离数据。</p>
 <fieldset disabled={publish.isPending} className="flex flex-wrap gap-2">
 <select aria-label="治理任务" className="border rounded bg-background p-2 text-sm" value={job} onChange={e=>setJob(e.target.value)}><option value="">选择已完成任务</option>{jobs.data?.filter(j=>j.status==="validated"&&!assets.data?.some(a=>a.job_id===j.id)).map(j=><option key={j.id}>{j.id}</option>)}</select>
 <input aria-label="资产名称" placeholder="资产名称" className="border rounded bg-background p-2 text-sm" maxLength={200} value={name} onChange={e=>setName(e.target.value)}/>
 <Button disabled={!job||!name.trim()||!assets.data||publish.isPending} onClick={()=>publish.mutate()}>注册资产</Button></fieldset>
 {publish.isError&&<p role="alert" className="text-sm text-destructive">{publish.error.message}</p>}</section>
 <section className="border rounded-md p-4 space-y-3"><h2 className="font-medium">资产目录</h2>
 {assets.isPending?<p className="text-sm">加载中…</p>:assets.data?.length===0?<p className="text-sm text-muted-foreground">暂无已注册资产</p>:null}
 <div className="overflow-auto"><table className="w-full text-left text-sm"><thead><tr>{["名称","版本","行数","字段数","操作"].map(t=><th className="p-2 text-xs text-muted-foreground" key={t}>{t}</th>)}</tr></thead><tbody>{assets.data?.map(a=><tr key={a.id} className="border-t"><td className="p-2">{a.name}</td><td className="p-2">v{a.manifest.version}</td><td className="p-2">{a.manifest.rows}</td><td className="p-2">{a.manifest.schema.length}</td><td className="p-2"><Button variant="ghost" onClick={()=>setSelected(a.id)}>查看</Button></td></tr>)}</tbody></table></div></section>
 {asset&&<section className="border rounded-md p-4 space-y-3"><h2 className="font-medium">{asset.name}</h2><div className="flex flex-wrap gap-2 items-center text-xs"><GitBranch size={14}/><span>源数据集 {asset.manifest.source_dataset_id}</span><span>→</span><span>治理任务 {asset.job_id}</span><span>→</span><span>资产 v{asset.manifest.version}</span></div><p className="text-xs text-muted-foreground">本体 {asset.manifest.ontology_id} / {asset.manifest.ontology_version} · 策略 {asset.manifest.policy_version}</p><p className="text-xs break-all">SHA256: {asset.manifest.sha256}</p><div className="flex flex-wrap gap-2">{[["schema","数据结构"],["quality","质量报告"],["lineage","字段血缘"]].map(([k,v])=><Button key={k} variant={tab===k?"default":"outline"} onClick={()=>setTab(k??"schema")}>{v}</Button>)}<Button variant="outline" onClick={()=>void detail.refetch()}>校验完整性</Button></div>{detail.isError&&<p role="alert" className="text-destructive text-sm">{detail.error.message}</p>}{detail.isFetching&&<p className="text-xs">校验中…</p>}{detail.data&&<p className="text-xs text-emerald-600">文件摘要及行数校验通过</p>}{tab==="quality"&&detail.data&&<div className="space-y-3"><div className="grid grid-cols-3 gap-2">{[["输入",detail.data.quality.total_rows],["通过",detail.data.quality.passed_rows],["隔离",detail.data.quality.rejected_rows]].map(([k,v])=><div key={k} className="border rounded p-3"><p className="text-xs">{k}</p><p className="text-xl tabular-nums">{v}</p></div>)}</div><div className="h-3 bg-muted rounded overflow-hidden"><div className="h-full bg-emerald-600" style={{width:(detail.data.quality.pass_ratio??0)*100+"%"}}/></div><p className="text-xs">规则通过率：{detail.data.quality.pass_ratio===null?"不适用":(detail.data.quality.pass_ratio*100).toFixed(1)+"%"}</p>{detail.data.quality.rules.map(r=><p key={r.node_id} className="text-sm">{r.node_id} · 失败 {r.failed_rows} 行</p>)}</div>}{tab==="lineage"&&detail.data&&<div className="space-y-2 max-h-96 overflow-auto">{detail.data.lineage.nodes.map(n=><div key={n.node_id} className="border rounded p-3 text-xs"><p>{n.field_id} → {n.concept_id} → {n.node_id}</p><p className="break-all">审核依据：{n.review_id}</p><pre className="whitespace-pre-wrap">{JSON.stringify(n.operator)}</pre></div>)}</div>}{tab==="schema"&&<div className="max-h-96 overflow-auto"><table className="w-full text-left text-sm"><thead><tr><th>字段</th><th>类型</th><th>可空</th></tr></thead><tbody>{asset.manifest.schema.map(f=><tr key={f.name} className="border-t"><td className="p-2">{f.name}</td><td>{f.type}</td><td>{f.nullable?"是":"否"}</td></tr>)}</tbody></table></div>}</section>}
 </div>
}
export function AssetPage(){return <WorkspaceLayout title="数据资产中心" description="治理产物注册、结构预览与来源追踪"><DatasetSelector>{(projectId,datasetId)=><Registry key={projectId+":"+datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

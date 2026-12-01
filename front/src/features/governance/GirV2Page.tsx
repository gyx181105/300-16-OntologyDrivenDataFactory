import { Link } from "react-router-dom"
import { useState } from "react"
import { useQuery, useMutation } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import { GirV2Result } from "./GirV2Result"
import { GirV2Dag } from "./GirV2Dag"
import { GitBranch, ShieldCheck } from "lucide-react"

type Ontology = { ontology_id:string; version:string; concepts:{concept_id:string;label:string}[] }
type Policy = { concept_id:string; normalize:"trim" | null; cast:"integer" | "decimal" | "date" | "string" | null; required:boolean; redact:boolean }
type Preview = { dag:{policy_version:string;nodes:{node_id:string;concept_id:string;review_id:string;depends_on:string[];operator:{kind:string;field_id:string}}[]}; columns:Record<string,string>;execution_hash:string;status:string;execution_enabled:boolean }

function Planner({projectId,datasetId}:{projectId:string;datasetId:string}) {
  const base = "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)
  const ontology = useQuery({queryKey:["gir-v2-ontology",projectId,datasetId],queryFn:async()=> (await apiClient.get<Ontology>(base+"/ontology")).data})
  const [concept,setConcept]=useState("")
  const [policies,setPolicies]=useState<Policy[]>([])
  const [version,setVersion]=useState("1.0.0")
  const preview=useMutation({mutationFn:async()=>{
    if(!ontology.data) throw new Error("本体尚未加载")
    return (await apiClient.post<Preview>(base+"/gir-v2/preview",{ontology_id:ontology.data.ontology_id,ontology_version:ontology.data.version,policy_version:version,policies})).data
  },onSuccess:()=>setStage("preview")})
  const jobs=useQuery({queryKey:["gir-v2-jobs",projectId,datasetId],queryFn:async()=> (await apiClient.get<{id:string;status:string;execution_hash:string;preview:Preview}[]>(base+"/gir-v2/jobs")).data})
  const [selectedJob,setSelectedJob]=useState("")
  const selected=jobs.data?.find(j=>j.id===selectedJob)||(!selectedJob?jobs.data?.[0]:undefined)
  const [stage,setStage]=useState<"policy"|"preview"|"jobs">("policy")
  const save=useMutation({mutationFn:async()=>{
    if(!ontology.data||!preview.data) throw new Error("请先编译")
    return (await apiClient.post<{id:string}>(base+"/gir-v2/jobs",{policy:{ontology_id:ontology.data.ontology_id,ontology_version:ontology.data.version,policy_version:version,policies},execution_hash:preview.data.execution_hash})).data
  },onSuccess:job=>{setSelectedJob(job.id);setStage("jobs");void jobs.refetch()}})
  const approve=useMutation({mutationFn:async(job:{id:string;execution_hash:string})=>apiClient.post(base+"/gir-v2/jobs/"+encodeURIComponent(job.id)+"/approve",{execution_hash:job.execution_hash}),onSuccess:()=>void jobs.refetch()})
  const execute=useMutation({mutationFn:async(job:{id:string;execution_hash:string})=>apiClient.post(base+"/gir-v2/jobs/"+encodeURIComponent(job.id)+"/execute",{execution_hash:job.execution_hash},{timeout:120000}),onSettled:()=>void jobs.refetch()})
  const change=(id:string,patch:Partial<Policy>)=>{setPolicies(old=>old.map(p=>p.concept_id===id?{...p,...patch}:p));preview.reset()}
  return <div className="space-y-5">
    <div className="flex items-center gap-2 border-b pb-3 text-sm"><GitBranch size={16}/><span>GIR 2.0</span><span className="text-muted-foreground">/ 本体策略编译</span></div>
    <nav aria-label="治理操作阶段" className="grid grid-cols-3 gap-2">{([{id:"policy",title:"配置策略",hint:policies.length+" 项策略"},{id:"preview",title:"检查计划",hint:preview.data?preview.data.dag.nodes.length+" 个算子":"尚未编译"},{id:"jobs",title:"审批与执行",hint:jobs.data?jobs.data.length+" 个任务":"加载任务"}] as const).map((s,i)=><button key={s.id} disabled={preview.isPending||save.isPending||approve.isPending||execute.isPending||(s.id==="preview"&&!preview.data)} onClick={()=>setStage(s.id)} className={"rounded-lg border p-3 text-left disabled:opacity-50 "+(stage===s.id?"border-foreground bg-muted":"hover:bg-muted/40")}><span className="block text-xs text-muted-foreground">STEP 0{i+1}</span><span className="block text-sm font-medium">{s.title}</span><span className="block text-xs text-muted-foreground">{s.hint}</span></button>)}</nav>
    {jobs.data?.length? <div className="flex items-center justify-between gap-2 rounded-md border p-3 text-sm"><span>发现已保存的治理任务，可直接继续审批或执行。</span><Button variant="outline" disabled={preview.isPending||save.isPending||approve.isPending||execute.isPending} onClick={()=>setStage("jobs")}>继续已有任务</Button></div>:null}
    {ontology.isError&&<ErrorState error={ontology.error} onRetry={()=>void ontology.refetch()}/>}
    <section hidden={stage!=="policy"} className="rounded-md border p-4 space-y-4">
      <h2 className="font-medium">01 · 配置概念治理策略</h2>
      <p className="text-xs text-muted-foreground">仅使用已保存的人工映射审核记录。当前仅生成待审批计划，不执行数据修改。</p>
      <fieldset disabled={preview.isPending||save.isPending} className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          <select aria-label="本体概念" className="border rounded bg-background p-2 text-sm" value={concept} onChange={e=>setConcept(e.target.value)}><option value="">选择本体概念</option>{ontology.data?.concepts.map(c=><option key={c.concept_id} value={c.concept_id}>{c.label} · {c.concept_id}</option>)}</select>
          <Button disabled={!concept||policies.some(p=>p.concept_id===concept)} onClick={()=>{setPolicies(p=>[...p,{concept_id:concept,normalize:"trim",cast:null,required:true,redact:false}]);preview.reset()}}>添加策略</Button>
          <label className="text-sm">策略版本 <input className="border rounded bg-background p-2 w-28" value={version} onChange={e=>{setVersion(e.target.value);preview.reset()}}/></label>
        </div>
        {policies.map(p=><div key={p.concept_id} className="flex flex-wrap items-center gap-4 border-t pt-3 text-sm">
          <span className="text-sm font-medium">{ontology.data?.concepts.find(c=>c.concept_id===p.concept_id)?.label??p.concept_id}<span className="block font-mono text-xs text-muted-foreground">{p.concept_id}</span></span>
          <label><input type="checkbox" checked={p.normalize!==null} onChange={e=>change(p.concept_id,{normalize:e.target.checked?"trim":null})}/> 去空格</label>
          <label><input type="checkbox" checked={p.required} onChange={e=>change(p.concept_id,{required:e.target.checked})}/> 必填</label>
          <label><input type="checkbox" checked={p.redact} onChange={e=>change(p.concept_id,{redact:e.target.checked})}/> 遮盖</label>
          <select aria-label="转换类型" className="border rounded bg-background p-1" value={p.cast??""} onChange={e=>change(p.concept_id,{cast:(e.target.value||null) as Policy["cast"]})}><option value="">不转换</option>{["string","integer","decimal","date"].map(t=><option key={t}>{t}</option>)}</select>
          <Button variant="ghost" onClick={()=>{setPolicies(old=>old.filter(x=>x.concept_id!==p.concept_id));preview.reset()}}>移除</Button>
        </div>)}
        <Button disabled={!ontology.data||!version.trim()||!policies.length||policies.some(p=>!p.normalize&&!p.cast&&!p.required&&!p.redact)||preview.isPending} onClick={()=>preview.mutate()}>{preview.isPending?"编译中…":"编译治理计划"}</Button>
      </fieldset>
    </section>
    {preview.isError&&<ErrorState error={preview.error} onRetry={()=>preview.mutate()}/>}
    {preview.data&&<section hidden={stage!=="preview"} className="rounded-md border p-4 space-y-4">
      <div className="flex items-center justify-between"><h2 className="font-medium">02 · 治理 DAG / {preview.data.dag.nodes.length} 个算子</h2><span className="flex gap-1 items-center text-xs text-muted-foreground"><ShieldCheck size={14}/> 待审批 · 禁止执行</span></div>
      <GirV2Dag steps={preview.data.dag.nodes} columns={preview.data.columns}/>
      <div className="flex flex-wrap gap-2"><Button variant="outline" disabled={save.isPending} onClick={()=>setStage("policy")}>返回修改策略</Button><Button disabled={save.isPending} onClick={()=>save.mutate()}>{save.isPending?"保存中…":"确认计划并提交审批"}</Button></div>
      <div className="overflow-x-auto"><table className="w-full text-left text-sm"><thead className="text-muted-foreground text-xs border-b"><tr>{["节点","字段","算子","依赖","审核来源"].map(t=><th key={t} className="p-2 font-medium">{t}</th>)}</tr></thead><tbody>{preview.data.dag.nodes.map(n=><tr key={n.node_id} className="border-b"><td className="p-2">{n.node_id}</td><td className="p-2">{preview.data?.columns[n.operator.field_id]}</td><td className="p-2 font-mono text-xs">{n.operator.kind}</td><td className="p-2">{n.depends_on.join(", ")||"—"}</td><td className="p-2 font-mono text-xs break-all">{n.review_id}</td></tr>)}</tbody></table></div>
      <p className="text-xs text-muted-foreground break-all">执行摘要：{preview.data.execution_hash}</p>
    </section>}
    {save.isError&&<ErrorState error={save.error} onRetry={()=>save.mutate()}/>}
    <section hidden={stage!=="jobs"} className="rounded-md border p-4 space-y-3">
      <h2 className="font-medium">03 · 审批与执行治理任务</h2>
      {jobs.isError&&<ErrorState error={jobs.error} onRetry={()=>void jobs.refetch()}/>}
      <select aria-label="治理任务" className="w-full border rounded bg-background p-2 text-sm" value={selected?.id??""} disabled={approve.isPending||execute.isPending} onChange={e=>{setSelectedJob(e.target.value);approve.reset();execute.reset()}}><option value="">选择已保存任务</option>{jobs.data?.map(j=><option key={j.id} value={j.id}>{({approved:"已审批",review_required:"待审批",running:"执行中",validated:"已完成",failed:"失败"} as Record<string,string>)[j.status]??j.status} · {j.id}</option>)}</select>
      {!selected&&<p className="text-sm text-muted-foreground">请选择已有任务，或返回配置策略创建新任务。</p>}{selected&&<><div className="rounded-md border p-3 text-sm"><strong>当前任务：</strong>{({review_required:"待审批，请确认计划",approved:"已审批，可执行治理",running:"执行中，请刷新状态",validated:"已完成，可注册数据资产",failed:"执行失败，请检查错误并创建新任务"} as Record<string,string>)[selected.status]??selected.status}</div><GirV2Dag steps={selected.preview.dag.nodes} columns={selected.preview.columns}/><p className="text-xs break-all">执行摘要：{selected.execution_hash}</p><Button disabled={selected.status!=="review_required"||approve.isPending||execute.isPending} onClick={()=>{if(window.confirm("确认审批当前保存的治理计划？"))approve.mutate(selected)}}>确认审批</Button><Button disabled={selected.status!=="approved"||execute.isPending||approve.isPending} onClick={()=>{if(window.confirm("确认执行已审批治理计划？"))execute.mutate(selected)}}>{execute.isPending?"执行中…":"执行治理（管理员）"}</Button><Button variant="outline" onClick={()=>void jobs.refetch()}>刷新状态</Button>{selected.status==="validated"&&<><GirV2Result base={base} jobId={selected.id}/><Link to="/exports" className="inline-flex rounded-md bg-foreground px-4 py-2 text-sm text-background">前往数据资产中心注册产物 →</Link></>}</>}
      {execute.isError&&<p role="alert" className="text-sm text-destructive">{execute.error.message}</p>}
      {approve.isError&&<p role="alert" className="text-sm text-destructive">{approve.error.message}</p>}
    </section>
  </div>
}
export function GirV2Page(){return <WorkspaceLayout hideHeading title="治理生产" description="GIR 2.0 · 本体策略与审核映射驱动的治理计划"><DatasetSelector>{(projectId,datasetId)=><Planner key={projectId+":"+datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

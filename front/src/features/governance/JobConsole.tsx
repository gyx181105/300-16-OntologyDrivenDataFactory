import { useState } from "react"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import type { GIRPlan, Policies } from "@/types/gir"
interface Job {id:string;status:string;plan:GIRPlan;plan_hash:string;input_hash:string;report:Record<string,unknown>|null}
export function JobConsole({projectId,datasetId,policies}:{projectId:string;datasetId:string;policies:Policies}){
 const [token,setToken]=useState("")
 const [jobs,setJobs]=useState<Job[]>([])
 const [job,setJob]=useState<Job|null>(null)
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState("")
 const base="/jobs/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)
 async function action(kind:"list"|"create"|"approve"|"execute"){
  setBusy(true);setError("")
  const config={headers:{Authorization:"Bearer "+token},timeout:120000}
  try{
   if(kind==="list"){setJobs((await apiClient.get<Job[]>(base,config)).data);setJob(null)}
   else if(kind==="create"){setJob((await apiClient.post<Job>(base,{policies},config)).data)}
   else if(job){const path=base+"/"+encodeURIComponent(job.id)+"/"+kind
    setJob((await apiClient.post<Job>(path,kind==="approve"?{plan_hash:job.plan_hash}:null,config)).data)}
  }catch{setError("请求失败：请检查角色凭证、任务状态或后端日志。执行超时后请先刷新任务列表。")}
  finally{setBusy(false);setToken("")}
 }
 return <section className="space-y-3 rounded border p-4"><h2 className="font-medium">治理任务与执行</h2><p className="text-xs text-muted-foreground">本地研发模式。每次操作输入对应角色令牌，不保存到浏览器存储。</p><input className="w-full rounded border bg-background p-2" type="password" autoComplete="off" placeholder="Operator / Reviewer Token" value={token} disabled={busy} onChange={e=>setToken(e.target.value)}/><div className="flex flex-wrap gap-2"><Button disabled={busy||!token} onClick={()=>void action("list")}>刷新任务</Button><Button disabled={busy||!token||!Object.keys(policies).length} onClick={()=>void action("create")}>创建持久化任务</Button></div>{error&&<p role="alert" className="text-sm text-red-600">{error}</p>}<div className="max-h-48 overflow-auto">{jobs.map(j=><button key={j.id} disabled={busy} className="block w-full border-b p-2 text-left text-xs" onClick={()=>setJob(j)}>{j.id} · {j.status}</button>)}</div>{job&&<div className="space-y-2"><p className="text-sm">任务状态：{job.status}</p><p className="break-all text-xs">计划摘要：{job.plan_hash}</p><p className="break-all text-xs">输入摘要：{job.input_hash}</p><details open><summary>持久化治理规则</summary><pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(job.plan.rules,null,2)}</pre></details><div className="flex gap-2"><Button disabled={busy||!token||job.status!=="review_required"} onClick={()=>void action("approve")}>审核并批准</Button><Button disabled={busy||!token||job.status!=="approved"} onClick={()=>void action("execute")}>执行治理</Button></div>{job.report&&<section><h3 className="font-medium">质量报告与产物血缘</h3><pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(job.report,null,2)}</pre></section>}</div>}</section>
}

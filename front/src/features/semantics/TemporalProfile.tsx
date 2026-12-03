import { useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"

type Candidate = {field_id:string;kind:string;phase:string|null;time_ref:string|null;status:string}
const kinds = ["unknown","static","time","observation","intervention","outcome"]
const labels:Record<string,string> = {unknown:"未确定",static:"静态",time:"时间",observation:"观测",intervention:"干预",outcome:"结局"}
const phases = ["baseline","preoperative","postoperative","followup"]

export function TemporalProfile({projectId,datasetId,fields}:{
  projectId:string;datasetId:string;fields:{field_id:string;name:string}[]
}) {
  const client=useQueryClient()
  const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/temporal/profile"
  const [rows,setRows]=useState<Candidate[]>([])
  const [version,setVersion]=useState("")
  const [dirty,setDirty]=useState(false)
  const load=useMutation({mutationFn:async()=>(await apiClient.get<{fields:Candidate[];updated_at:string}>(base)).data,
    onSuccess:d=>{setRows(d.fields);setVersion(d.updated_at);setDirty(false)}})
  const save=useMutation({mutationFn:async()=>(await apiClient.put<{fields:Candidate[];updated_at:string}>(base,{updated_at:version,fields:rows})).data,
    onSuccess:d=>{setRows(d.fields);setVersion(d.updated_at);setDirty(false);void client.invalidateQueries({queryKey:["table-ontology-draft",projectId,datasetId]})}})
  const names=new Map(fields.map(f=>[f.field_id,f.name]))
  const times=rows.filter(r=>r.kind==="time")
  const busy=load.isPending||save.isPending
  function edit(id:string,patch:Partial<Candidate>){
    setDirty(true)
    setRows(old=>old.map(r=>r.field_id===id?{...r,...patch,status:"proposed"}:r))
  }
  return <section className="rounded-lg border p-4 space-y-3">
    <div className="flex items-center justify-between gap-3">
      <div><h3 className="font-semibold">时间语义分析与审核</h3><p className="text-sm text-muted-foreground">人工确认字段类型、阶段和真实时间来源；未知日期保持为空。</p></div>
      <div className="flex gap-2"><Button variant="outline" disabled={busy} onClick={()=>{if(!dirty||window.confirm("放弃未保存的时间映射？"))load.mutate()}}>加载时间字段</Button>
      <Button disabled={busy||!version||!dirty} onClick={()=>save.mutate()}>保存审核</Button></div>
    </div>
    {(load.isError||save.isError)&&<p role="alert" className="text-sm text-destructive">{load.error?.message||save.error?.message}</p>}
    {version&&<><p className="text-sm">字段 {rows.length} · 时间字段 {times.length} · {dirty?"未保存":"已加载"}</p>
    <div className="max-h-96 overflow-auto"><table className="w-full text-sm text-left"><thead><tr><th>字段</th><th>类型</th><th>阶段</th><th>时间来源</th></tr></thead>
    <tbody>{rows.map(r=><tr key={r.field_id} className="border-t"><td className="py-2">{names.get(r.field_id)??r.field_id}</td>
      <td><select className="rounded border bg-background p-1" disabled={busy} value={r.kind} onChange={e=>edit(r.field_id,{kind:e.target.value,time_ref:null})}>{kinds.map(k=><option key={k} value={k}>{labels[k]}</option>)}</select></td>
      <td><select className="rounded border bg-background p-1" disabled={busy} value={r.phase??""} onChange={e=>edit(r.field_id,{phase:e.target.value||null})}><option value="">未知</option>{phases.map(p=><option key={p}>{p}</option>)}</select></td>
      <td><select className="rounded border bg-background p-1" disabled={busy||!["observation","intervention","outcome"].includes(r.kind)} value={r.time_ref??""} onChange={e=>edit(r.field_id,{time_ref:e.target.value||null})}><option value="">未关联</option>{times.filter(t=>t.field_id!==r.field_id).map(t=><option key={t.field_id} value={t.field_id}>{names.get(t.field_id)??t.field_id}</option>)}</select></td>
    </tr>)}</tbody></table></div></>}
  </section>
}

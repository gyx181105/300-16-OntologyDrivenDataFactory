import { useEffect, useMemo, useState } from "react"
import { useMutation, useQueryClient } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { Badge } from "@/components/ui/badge"

type Evidence = {physical_type?:string;sample_count?:number;parseable_dates?:number;name_hint?:boolean}
type Candidate = {
  field_id:string;kind:string;phase:string|null;time_ref:string|null;status:string
  evidence?:Evidence
}
type Filter = "candidates"|"time"|"unlinked"|"all"

const kinds = ["unknown","static","time","observation","intervention","outcome"]
const labels:Record<string,string> = {
  unknown:"未确定",static:"静态",time:"时间",observation:"观测",intervention:"干预",outcome:"结局",
}
const phases = ["baseline","preoperative","postoperative","followup"]
const linkedKinds = new Set(["observation","intervention","outcome"])
const kindRank:Record<string,number> = {
  time:0,observation:1,intervention:1,outcome:1,static:2,unknown:3,
}

function hasDateSignal(r:Candidate){
  const e=r.evidence
  if(!e) return false
  const physical=(e.physical_type??"").toLowerCase()
  if(physical.startsWith("date")||physical.startsWith("timestamp")||physical.startsWith("datetime")) return true
  return (e.parseable_dates??0)>0
}

function isCandidate(r:Candidate){
  return r.kind!=="unknown"||hasDateSignal(r)
}

function evidenceText(r:Candidate){
  const e=r.evidence
  if(!e) return "—"
  const parts:string[]=[]
  if(e.physical_type) parts.push(e.physical_type)
  if(e.sample_count!=null&&e.parseable_dates!=null&&e.sample_count>0){
    parts.push(`样例 ${e.parseable_dates}/${e.sample_count} 可解析`)
  }else if(e.parseable_dates){
    parts.push(`${e.parseable_dates} 可解析`)
  }
  if(e.name_hint) parts.push("名称/业务名提示")
  if(r.phase&&r.kind!=="time") parts.push(`阶段词→${r.phase}`)
  return parts.length?parts.join(" · "):"—"
}

function rank(r:Candidate){
  const base=kindRank[r.kind]??9
  const needsLink=linkedKinds.has(r.kind)&&!r.time_ref?0:1
  const signal=hasDateSignal(r)?0:1
  return base*10+needsLink*2+signal
}

export function TemporalProfile({projectId,datasetId,fields}:{
  projectId:string;datasetId:string;fields:{field_id:string;name:string}[]
}) {
  const client=useQueryClient()
  const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/temporal/profile"
  const [rows,setRows]=useState<Candidate[]>([])
  const [version,setVersion]=useState("")
  const [dirty,setDirty]=useState(false)
  const [filter,setFilter]=useState<Filter>("candidates")

  const load=useMutation({
    mutationFn:async()=>(await apiClient.get<{fields:Candidate[];updated_at:string}>(base)).data,
    onSuccess:d=>{
      setRows(d.fields)
      setVersion(d.updated_at)
      // 自动建议尚未落库时允许直接「保存审核」，不必先改一行
      setDirty(d.fields.some(f=>f.status==="proposed"))
    },
  })
  const save=useMutation({
    mutationFn:async()=>(await apiClient.put<{fields:Candidate[];updated_at:string}>(base,{
      updated_at:version,
      fields:rows.map(({field_id,kind,phase,time_ref})=>({field_id,kind,phase,time_ref})),
    })).data,
    onSuccess:d=>{
      setRows(d.fields)
      setVersion(d.updated_at)
      setDirty(false)
      void client.invalidateQueries({queryKey:["table-ontology-draft",projectId,datasetId]})
    },
  })

  useEffect(()=>{load.mutate()},[projectId,datasetId]) // eslint-disable-line react-hooks/exhaustive-deps

  const names=new Map(fields.map(f=>[f.field_id,f.name]))
  const times=useMemo(()=>rows.filter(r=>r.kind==="time"),[rows])
  const candidates=useMemo(()=>rows.filter(isCandidate),[rows])
  const unlinked=useMemo(()=>rows.filter(r=>linkedKinds.has(r.kind)&&!r.time_ref),[rows])
  const proposed=useMemo(()=>rows.some(r=>r.status==="proposed"),[rows])
  const canSave=Boolean(version)&&dirty
  const busy=load.isPending||save.isPending
  const saveHint=!version?"请先加载"
    :!dirty?"已全部保存"
    :proposed?"将采纳当前自动建议并落库"
    :"保存人工修改"

  const visible=useMemo(()=>{
    const list=filter==="all"?rows
      :filter==="time"?times
      :filter==="unlinked"?unlinked
      :candidates
    return [...list].sort((a,b)=>rank(a)-rank(b)||a.field_id.localeCompare(b.field_id))
  },[rows,filter,times,unlinked,candidates])

  function edit(id:string,patch:Partial<Candidate>){
    setDirty(true)
    setRows(old=>old.map(r=>r.field_id===id?{...r,...patch,status:"proposed"}:r))
  }

  function reload(){
    if(!dirty||window.confirm("放弃未保存的时间映射？")) load.mutate()
  }

  const filters: {id:Filter;label:string;count:number}[] = [
    {id:"candidates",label:"待审候选",count:candidates.length},
    {id:"time",label:"时间锚点",count:times.length},
    {id:"unlinked",label:"未关联来源",count:unlinked.length},
    {id:"all",label:"全部字段",count:rows.length},
  ]

  return <section className="rounded-lg border p-4 space-y-3">
    <div className="flex items-center justify-between gap-3">
      <div>
        <h3 className="font-semibold">时间语义分析与审核</h3>
        <p className="text-sm text-muted-foreground">优先审核自动识别的时间锚点与观测字段；未知日期保持为空。</p>
      </div>
      <div className="flex gap-2">
        <Button variant="outline" disabled={busy} onClick={reload}>重新加载</Button>
        <Button disabled={busy||!canSave} title={saveHint} onClick={()=>save.mutate()}>保存审核</Button>
      </div>
    </div>

    {(load.isError||save.isError)&&(
      <p role="alert" className="text-sm text-destructive">{load.error?.message||save.error?.message}</p>
    )}
    {save.isSuccess&&!dirty&&!save.isError&&(
      <p className="text-sm text-muted-foreground" role="status">时间映射已保存。</p>
    )}

    {version&&<>
      <div className="flex flex-wrap items-center gap-2 text-sm">
        <span>
          锚点 {times.length} · 候选 {candidates.length} · 待关联 {unlinked.length} · 全表 {rows.length}
          {" · "}{dirty?(proposed?"有待保存的自动建议":"未保存"):"已保存"}
        </span>
      </div>
      <div className="flex flex-wrap gap-2" role="tablist" aria-label="时间字段筛选">
        {filters.map(f=>(
          <Button
            key={f.id}
            size="sm"
            variant={filter===f.id?"default":"outline"}
            aria-pressed={filter===f.id}
            disabled={busy}
            onClick={()=>setFilter(f.id)}
          >
            {f.label} {f.count}
          </Button>
        ))}
      </div>

      {visible.length===0?(
        <p className="text-sm text-muted-foreground py-6 text-center">
          {filter==="candidates"
            ?"当前没有自动识别到时间候选。可切换「全部字段」手动标注，或检查字段物理类型与样例日期。"
            :"当前筛选下没有字段。"}
        </p>
      ):(
        <div className="max-h-96 overflow-auto">
          <table className="w-full text-sm text-left">
            <thead>
              <tr>
                <th className="sticky top-0 bg-background py-2">字段</th>
                <th className="sticky top-0 bg-background">类型</th>
                <th className="sticky top-0 bg-background">阶段</th>
                <th className="sticky top-0 bg-background">时间来源</th>
                <th className="sticky top-0 bg-background">识别依据</th>
              </tr>
            </thead>
            <tbody>
              {visible.map(r=>{
                const name=names.get(r.field_id)??r.field_id
                const highlight=r.kind==="time"||hasDateSignal(r)
                return <tr key={r.field_id} className={`border-t ${highlight?"bg-primary/5":""}`}>
                  <td className="py-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span>{name}</span>
                      {r.kind==="time"&&<Badge variant="secondary">时间锚点</Badge>}
                      {linkedKinds.has(r.kind)&&!r.time_ref&&<Badge variant="outline">待关联</Badge>}
                    </div>
                  </td>
                  <td>
                    <select className="rounded border bg-background p-1" disabled={busy} value={r.kind}
                      onChange={e=>edit(r.field_id,{kind:e.target.value,time_ref:null})}>
                      {kinds.map(k=><option key={k} value={k}>{labels[k]}</option>)}
                    </select>
                  </td>
                  <td>
                    <select className="rounded border bg-background p-1" disabled={busy} value={r.phase??""}
                      onChange={e=>edit(r.field_id,{phase:e.target.value||null})}>
                      <option value="">未知</option>
                      {phases.map(p=><option key={p}>{p}</option>)}
                    </select>
                  </td>
                  <td>
                    <select className="rounded border bg-background p-1"
                      disabled={busy||!linkedKinds.has(r.kind)}
                      value={r.time_ref??""}
                      onChange={e=>edit(r.field_id,{time_ref:e.target.value||null})}>
                      <option value="">未关联</option>
                      {times.filter(t=>t.field_id!==r.field_id).map(t=>(
                        <option key={t.field_id} value={t.field_id}>{names.get(t.field_id)??t.field_id}</option>
                      ))}
                    </select>
                  </td>
                  <td className="text-muted-foreground text-xs max-w-[14rem]">{evidenceText(r)}</td>
                </tr>
              })}
            </tbody>
          </table>
        </div>
      )}
    </>}
  </section>
}

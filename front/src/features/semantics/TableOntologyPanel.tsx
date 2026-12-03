import { TemporalProfile } from "./TemporalProfile"
import { SemanticProduction } from "./SemanticProduction"
import { OntologyWorkbench, type EditPayload } from "./OntologyWorkbench"
import { useEffect, useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "react-router-dom"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import type { GirPolicySeed } from "@/features/governance/gir-seed"

type Draft = {
  concepts: {concept_id:string;label:string;description:string}[]
  mappings: {field_id:string;concept_id:string|null;business_name?:string;description:string}[]
  relations: {subject:string;predicate:string;object:string}[]
  rules: {concept_id:string;description:string}[]
}

type Result = {
  sampled_rows: number
  total_rows: number
  fields: {field_id:string;name:string;physical_type:string;examples?:(string|number|boolean)[]}[]
  draft: Draft
  status: string
  reviews?: EditPayload["reviews"]
  business_names?: Record<string,string>
}

type SavedDraft = {
  project_id: string
  dataset_id: string
  content_hash: string | null
  sample_limit: number | null
  created_at: string | null
  updated_at: string | null
  status: string
  stale: boolean
  result: Result
}

type Stage = {id:string;label:string}

type Job = {
  job_id: string
  status: "queued" | "running" | "succeeded" | "failed"
  stage: string
  stage_index: number
  stage_count: number
  message: string
  detail: string
  error: string | null
  result: Result | null
  stages: Stage[]
  elapsed_seconds: number
  sample_limit: number
}

const FALLBACK_STAGES: Stage[] = [
  {id:"load_snapshot",label:"读取本地数据快照"},
  {id:"sample_context",label:"按字段抽取代表值"},
  {id:"call_model",label:"调用语义模型生成本体"},
  {id:"validate_draft",label:"校验结构并组装草案"},
  {id:"done",label:"生成完成"},
]

function formatElapsed(seconds: number) {
  if (seconds < 60) return `${seconds.toFixed(1)} 秒`
  const mins = Math.floor(seconds / 60)
  const rest = seconds - mins * 60
  return `${mins} 分 ${rest.toFixed(0)} 秒`
}

function formatUpdatedAt(value: string | null | undefined) {
  if (!value) return null
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString()
}

export function TableOntologyPanel({projectId,datasetId}:{projectId:string;datasetId:string}) {
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const [dirty,setDirty]=useState(false)
  const [limit,setLimit]=useState(3)
  const [jobId,setJobId]=useState<string|null>(null)
  const [startedAt,setStartedAt]=useState<number|null>(null)
  const [now,setNow]=useState(()=>Date.now())
  const [progressOpen,setProgressOpen]=useState(false)
  const [controlsOpen,setControlsOpen]=useState(false)

  const draftQuery=useQuery({
    queryKey:["table-ontology-draft",projectId,datasetId],
    refetchOnWindowFocus:false,
    refetchOnReconnect:false,
    staleTime:Infinity,
    queryFn:async()=>{
      try {
        return (await apiClient.get<SavedDraft>(
          "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/table-ontology/draft"
        )).data
      } catch (error: unknown) {
        const status=(error as {status?:number;response?:{status?:number}})?.status??(error as {response?:{status?:number}})?.response?.status
        if (status===404) return null
        throw error
      }
    },
  })

  const start=useMutation({
    mutationFn:async()=>(await apiClient.post<Job>(
      "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/table-ontology/jobs",
      {sample_limit:limit})).data,
    onSuccess:(job)=>{
      setJobId(job.job_id)
      setStartedAt(Date.now())
      setProgressOpen(true)
      setControlsOpen(false)
    },
  })

  const jobQuery=useQuery({
    queryKey:["table-ontology-job",projectId,datasetId,jobId],
    enabled:!!jobId,
    refetchInterval:(query)=>{
      const status=query.state.data?.status
      return status==="queued"||status==="running"?800:false
    },
    queryFn:async()=>(await apiClient.get<Job>(
      "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/table-ontology/jobs/"+encodeURIComponent(jobId!)
    )).data,
  })

  const job=jobQuery.data
  const busy=start.isPending|| (!!jobId&&!job&&!jobQuery.isError)||job?.status==="queued"||job?.status==="running"
  const jobResult=job?.status==="succeeded"?job.result??undefined:undefined
  const savedDraft=draftQuery.data
  // 编辑/保存必须基于已落盘草案（含 updated_at）；不能只用 job 内存结果，否则保存会 422 且像「没反应」
  const result=savedDraft?.result
  const displayResult=result??jobResult
  const draftReady=!!savedDraft?.updated_at&&!savedDraft.stale
  const draftLoading=!!jobId&&job?.status==="succeeded"&&(draftQuery.isFetching||!draftReady)

  const persistDraft=async(value:EditPayload)=>{
    const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)
    let updatedAt=savedDraft?.updated_at
    if(!updatedAt){
      const fresh=await queryClient.fetchQuery({
        queryKey:["table-ontology-draft",projectId,datasetId],
        queryFn:async()=>(await apiClient.get<SavedDraft>(base+"/table-ontology/draft")).data,
      })
      updatedAt=fresh.updated_at
    }
    if(!updatedAt) throw new Error("草案尚未就绪，请稍后重试")
    try{
      return (await apiClient.put<SavedDraft>(base+"/table-ontology/draft",{
        ...value,updated_at:updatedAt,
      })).data
    }catch(error:unknown){
      const status=(error as {status?:number})?.status
      if(status===409){
        void queryClient.invalidateQueries({queryKey:["table-ontology-draft",projectId,datasetId]})
        throw new Error("草案已变化，已重新加载；请再点一次保存")
      }
      throw error
    }
  }

  const save=useMutation({
    mutationFn:persistDraft,
    onSuccess:(saved)=>{queryClient.setQueryData(["table-ontology-draft",projectId,datasetId],saved);setJobId(null);setDirty(false);void queryClient.invalidateQueries({queryKey:["semantic-production",projectId,datasetId]})}
  })
  const promote=useMutation({
    mutationFn:async(value:EditPayload)=>{
      const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)
      if(dirty||!savedDraft?.updated_at){
        const saved=await persistDraft(value)
        queryClient.setQueryData(["table-ontology-draft",projectId,datasetId],saved)
        setDirty(false)
      }
      return (await apiClient.post<{
        ontology_id:string
        ontology_version:string
        policy_version:string
        promoted_fields:number
        policies:GirPolicySeed["policies"]
      }>(base+"/table-ontology/draft/promote-to-gir")).data
    },
    onSuccess:(data)=>{
      void queryClient.invalidateQueries({queryKey:["gir-v2-ontology",projectId,datasetId]})
      void queryClient.invalidateQueries({queryKey:["production-progress",projectId,datasetId]})
      navigate("/gir-v2",{
        state:{
          seed:{
            ontology_id:data.ontology_id,
            ontology_version:data.ontology_version,
            policy_version:data.policy_version,
            policies:data.policies,
            promoted_fields:data.promoted_fields,
          } satisfies GirPolicySeed,
        },
      })
    },
  })
  const fromSaved=!jobResult&&!!savedDraft?.result
  const stages=job?.stages?.length?job.stages:FALLBACK_STAGES
  const activeIndex=job?job.stage_index: -1
  const failed=job?.status==="failed"
  const errorMessage=start.error?.message||(failed?job?.error||"生成失败":null)||(jobQuery.isError?jobQuery.error.message:null)||(draftQuery.isError?draftQuery.error.message:null)
  const hasDraft=!!displayResult
  const exampleFields=displayResult?displayResult.fields.filter(f=>(f.examples?.length??0)>0).length:0

  useEffect(()=>{
    if(job?.status==="succeeded"){
      void queryClient.invalidateQueries({queryKey:["table-ontology-draft",projectId,datasetId]})
      setProgressOpen(false)
      void queryClient.invalidateQueries({queryKey:["semantic-production",projectId,datasetId]})
    }
  },[job?.status,projectId,datasetId,queryClient])

  useEffect(()=>{
    if(!busy) return
    const timer=window.setInterval(()=>setNow(Date.now()),250)
    return ()=>window.clearInterval(timer)
  },[busy])

  const liveElapsed=job
    ? Math.max(job.elapsed_seconds, startedAt? (now-startedAt)/1000 : job.elapsed_seconds)
    : startedAt && busy ? (now-startedAt)/1000 : 0

  const regenerate=()=>{
    if(dirty&&!window.confirm("存在未保存编辑，确定放弃？")) return
    if(hasDraft&&!window.confirm("重新生成将覆盖当前草案和审核结果，确定继续？")) return
    start.reset()
    save.reset()
    setJobId(null)
    start.mutate()
  }

  return <section className="space-y-4">
    {!hasDraft||controlsOpen||busy||failed?(
      <div className="rounded-lg border p-4 space-y-3">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h2 className="font-semibold">{hasDraft?"重新生成本体":"整表本体生成"}</h2>
            <p className="text-sm text-muted-foreground">按字段抽取代表值 + 少量关联行 → 语义模型 → 待审核草案。</p>
          </div>
          {hasDraft&&!busy&&(
            <Button variant="outline" size="sm" onClick={()=>setControlsOpen(false)}>收起</Button>
          )}
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-sm">关联行样本 <input type="number" min={1} max={20} value={limit} disabled={busy} onChange={e=>setLimit(Number(e.target.value))} className="w-20 rounded border bg-background p-2"/></label>
          <Button disabled={busy||save.isPending||!Number.isInteger(limit)||limit<1||limit>20} onClick={regenerate}>{busy?"生成中…":(hasDraft?"重新生成":"生成本体")}</Button>
        </div>
        {errorMessage&&<p role="alert" className="text-sm text-destructive">{errorMessage}</p>}
      </div>
    ):(
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border px-3 py-2">
        <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
          <span className="font-medium text-foreground">本体草案</span>
          <span>·</span>
          <span>{fromSaved?"已恢复":"本次生成"}</span>
          {formatUpdatedAt(savedDraft?.updated_at)&&<><span>·</span><span>{formatUpdatedAt(savedDraft?.updated_at)}</span></>}
          {savedDraft?.stale&&<span className="text-destructive">· 数据已变更，建议重生成</span>}
          <span>·</span>
          <span>概念 {displayResult!.draft.concepts.length}</span>
          <span>·</span>
          <span>关系 {displayResult!.draft.relations.length}</span>
          <span>·</span>
          <span>字段 {exampleFields}/{displayResult!.fields.length}</span>
          <span>·</span>
          <span>关联行 {displayResult!.sampled_rows}/{displayResult!.total_rows}</span>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={()=>setControlsOpen(true)}>生成设置</Button>
          <Button size="sm" disabled={busy||save.isPending} onClick={regenerate}>重新生成</Button>
        </div>
      </div>
    )}

    {(busy||(job&&(progressOpen||failed)))&&(
      <div className="rounded-lg border p-4 space-y-4" aria-live="polite">
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <h3 className="font-medium">生成过程</h3>
            <p className="text-sm text-muted-foreground">{start.isPending&&!job?"正在创建生成任务…":(job?.message||"任务排队中…")}{job?.detail?` · ${job.detail}`:""}</p>
          </div>
          <div className="flex items-center gap-3">
            <div className="text-right">
              <div className="text-xs text-muted-foreground">已用时间</div>
              <div className="text-lg font-semibold tabular-nums">{formatElapsed(liveElapsed)}</div>
            </div>
            {!busy&&job?.status==="succeeded"&&(
              <Button variant="outline" size="sm" onClick={()=>setProgressOpen((open)=>!open)}>{progressOpen?"收起":"展开"}</Button>
            )}
          </div>
        </div>

        {(busy||progressOpen||failed)&&(
          <>
            <div className="h-2 overflow-hidden rounded bg-muted">
              <div
                className={"h-full transition-all "+(failed?"bg-destructive":job?.status==="succeeded"?"bg-foreground":"bg-foreground/70")}
                style={{width: `${Math.max(6, ((failed?activeIndex:job?.status==="succeeded"?stages.length:activeIndex+1)/stages.length)*100)}%`}}
              />
            </div>
            <ol className="space-y-2">
              {stages.map((stage, index)=>{
                const done=job?.status==="succeeded"||index<activeIndex
                const current=!failed&&(job?.status==="queued"||job?.status==="running")&&index===activeIndex
                const isFailed=failed&&index===activeIndex
                return <li key={stage.id} className={"flex items-start gap-3 rounded border px-3 py-2 text-sm "+(current?"border-foreground bg-muted/40":isFailed?"border-destructive/50 bg-destructive/5":"")}>
                  <span className={"mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[11px] "+(
                    done?"border-foreground bg-foreground text-background":
                    current?"border-foreground":
                    isFailed?"border-destructive text-destructive":
                    "border-muted-foreground/40 text-muted-foreground"
                  )}>{done?"✓":index+1}</span>
                  <div className="min-w-0 flex-1">
                    <div className="font-medium">{stage.label}</div>
                    {current&&<p className="text-xs text-muted-foreground">进行中{job?.detail?` · ${job.detail}`:""}</p>}
                    {done&&index===activeIndex&&job?.status==="succeeded"&&<p className="text-xs text-muted-foreground">已完成</p>}
                    {isFailed&&<p className="text-xs text-destructive">{job?.error||"本阶段失败"}</p>}
                  </div>
                </li>
              })}
            </ol>
          </>
        )}
      </div>
    )}

    {draftLoading&&!busy&&(
      <p className="text-sm text-muted-foreground" aria-live="polite">正在加载可保存的草案…</p>
    )}
    {draftReady&&result&&!busy&&<>
      {(save.isError||promote.isError)&&(
        <p role="alert" className="rounded border border-destructive/40 bg-destructive/10 px-3 py-2 text-sm text-destructive">
          {save.error?.message||promote.error?.message}
        </p>
      )}
      {save.isSuccess&&!dirty&&!promote.isSuccess&&<p role="status" className="text-sm text-muted-foreground">编辑与审核已保存</p>}
      <TemporalProfile key={savedDraft.updated_at} projectId={projectId} datasetId={datasetId} fields={result.fields}/>
      <OntologyWorkbench
        key={`${projectId}:${datasetId}:${savedDraft.updated_at}`}
        draft={result.draft}
        fields={result.fields}
        reviews={result.reviews}
        businessNames={result.business_names}
        busy={save.isPending}
        promoteBusy={promote.isPending}
        saveError={save.isError?save.error.message:undefined}
        onDirtyChange={setDirty}
        onSave={value=>save.mutate(value)}
        onPromote={value=>promote.mutate(value)}
      />
    </>}
    {draftReady&&savedDraft&&!savedDraft.stale&&!busy&&!dirty&&<SemanticProduction projectId={projectId} datasetId={datasetId}/>}
  </section>
}

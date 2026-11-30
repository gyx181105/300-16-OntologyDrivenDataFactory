import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"

type Evidence={channel:string;support:number;source:string;polarity:string}
type Result={fields:{name:string;sir:{field_id:string;semantic_type:string;physical_type:string;decision:{status:string;concept_id:string|null;scores:Record<string,number>;reason:string};candidates:{concept_id:string;evidence:Evidence[];violations:string[]}[]}}[];offset:number;total:number;reasoning_enabled:boolean;index_reused:boolean;runtime_reused:boolean;elapsed_seconds:number}
function Inspector({projectId,datasetId}:{projectId:string;datasetId:string}){
 const [offset,setOffset]=useState(0)
 const [selected,setSelected]=useState("")
 const query=useMutation({mutationFn:async(start:number)=>(await apiClient.post<Result>("/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/cognitive-v2",{offset:start,limit:5},{timeout:300000})).data,onSuccess:r=>{setOffset(r.offset);setSelected(r.fields[0]?.sir.field_id??"")}})
 const field=query.data?.fields.find(f=>f.sir.field_id===selected)
 return <div className="space-y-4">
 <div className="border rounded-md p-4 space-y-2"><h2 className="font-medium">HEAE 2.0 · 多证据语义仲裁</h2><p className="text-xs text-muted-foreground">业务数据仅本地推理。云端 DeepSeek 配置保留，但不发送真实字段元数据。未配置本地语言模型时仅检索与仲裁。</p><Button disabled={query.isPending} onClick={()=>query.mutate(offset)}>{query.isPending?"分析中…":"分析当前批次"}</Button>{query.isError&&<p role="alert" className="text-sm text-destructive">{query.error.message}</p>}</div>
 {query.data&&<><div className="flex flex-wrap items-center gap-3 text-xs"><span>{query.data.reasoning_enabled?"本地推理":"本地检索模式"}</span><span>{query.data.elapsed_seconds.toFixed(2)} 秒</span><span>{query.data.index_reused?'索引复用':'索引新建'}</span><span>{query.data.runtime_reused?'模型实例复用':'模型实例新建'}</span><span>{offset+1}–{offset+query.data.fields.length} / {query.data.total}</span><Button variant="outline" disabled={offset===0||query.isPending} onClick={()=>query.mutate(Math.max(0,offset-5))}>上一批</Button><Button variant="outline" disabled={offset+5>=query.data.total||query.isPending} onClick={()=>query.mutate(offset+5)}>下一批</Button></div>
 <div className="grid lg:grid-cols-[minmax(240px,1fr)_2fr] gap-3"><div className="border rounded-md overflow-hidden">{query.data.fields.map(f=><button key={f.sir.field_id} onClick={()=>setSelected(f.sir.field_id)} className={"block w-full text-left p-3 border-b text-sm "+(selected===f.sir.field_id?"bg-muted":"")}><span className="block font-medium">{f.name}</span><span className="text-xs text-muted-foreground">{f.sir.semantic_type} · {f.sir.decision.status}</span></button>)}</div>
 {field&&<section className="border rounded-md p-4 space-y-3"><h2 className="font-medium">{field.name}</h2><p className="text-xs">建议概念：{field.sir.decision.concept_id??"未确定"} · 待人工审核</p><p className="text-xs text-muted-foreground">{field.sir.decision.reason}</p>{field.sir.candidates.map(c=><div key={c.concept_id} className="border rounded p-3 space-y-2"><div className="flex justify-between gap-2 text-sm"><span>{c.concept_id}</span><span>{field.sir.decision.scores[c.concept_id]?.toFixed(3)??"—"}</span></div>{c.violations.map(v=><p key={v} className="text-xs text-destructive">{v}</p>)}{c.evidence.map((e,i)=><div key={i} className="grid grid-cols-[100px_1fr_45px] items-center gap-2 text-xs"><span>{e.channel}</span><div className="h-2 rounded bg-muted"><div className="h-full rounded bg-foreground/50" style={{width:e.support*100+"%"}}/></div><span>{e.support.toFixed(2)}</span></div>)}</div>)}<p className="text-xs text-muted-foreground">仲裁分数不是概率。本页只读，不自动保存映射。</p></section>}</div></>}
 </div>
}
export function CognitivePage(){return <WorkspaceLayout title="智能语义工作台" description="HEAE 2.0 · 本地混合检索与证据仲裁"><DatasetSelector>{(projectId,datasetId)=><Inspector key={projectId+":"+datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

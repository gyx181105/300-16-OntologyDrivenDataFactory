import { useState } from "react"
import { useQuery, useMutation } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { WorkspaceScopeSelects } from "@/components/common/WorkspaceScopeSelects"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
type Field={field_id:string;label:string;name:string;role:string}
type Preview={ready:boolean;source_rows:number;eligible_entities:number;duplicate_entities:number;excluded:Record<string,number>;counts:Record<string,number>;missing_by_feature:Record<string,number>}
const control="rounded-md border bg-background px-3 py-2 text-sm"
function Builder({projectId,datasetId}:{projectId:string;datasetId:string}){
 const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/training"
 const [mode,setMode]=useState("static")
 const [entity,setEntity]=useState("")
 const [features,setFeatures]=useState<string[]>([])
 const [label,setLabel]=useState("")
 const [definition,setDefinition]=useState("")
 const [ratio,setRatio]=useState(70)
 const [confirmed,setConfirmed]=useState(false)
 const [search,setSearch]=useState("")
 const query=useQuery({queryKey:[base,"config"],queryFn:async()=>(await apiClient.get<{fields:Field[]}>(base+"/config")).data})
 const fields=query.data?.fields??[]
 const config={mode,entity_field:entity,features,label:mode==="supervised"?label:null,label_definition:mode==="supervised"?definition:null,train_percent:ratio,baseline_confirmed:confirmed}
 const key=JSON.stringify(config)
 const check=useMutation({mutationFn:async()=>({key,report:(await apiClient.post<Preview>(base+"/preview",config)).data})})
 const report=check.data?.key===key?check.data.report:null
 const ready=!!entity&&features.length>0&&confirmed&&(mode!=="supervised"||!!label&&!!definition.trim())
 const job=useMutation({mutationFn:async()=>{
   const res=await apiClient.post(base+"/export",{mode,entity_field:entity,features,label:mode==="supervised"?label:null,label_definition:mode==="supervised"?definition:null,train_percent:ratio,baseline_confirmed:confirmed},{responseType:"blob"})
   const url=URL.createObjectURL(res.data);const a=document.createElement("a");a.href=url;a.download="training-dataset.zip";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 }})
 const reset=()=>{setConfirmed(false);check.reset();job.reset()}
 return <div className="mx-auto max-w-6xl space-y-4">
 <section className="rounded-lg border p-4 space-y-3">
 <h2 className="font-semibold">1. 选择训练目标</h2>
 <div className="flex flex-wrap gap-2">{[["static","基础特征"],["self_supervised","自监督学习"],["supervised","预测模型"]].map(([id,title])=><button key={id} className={control+(mode===id?" ring-2 ring-primary":"")} onClick={()=>{setMode(id);setLabel("");reset()}}>{title}</button>)}</div>
 <p className="text-xs text-muted-foreground">基线单实体单记录导出；时序及状态转移待纵向数据校验。自监督掩码任务由训练端生成。</p>
 </section>
 <section className="rounded-lg border p-4 space-y-3">
 <h2 className="font-semibold">2. 确认训练字段</h2>
 {query.isPending&&<p>读取已审核本体…</p>}{query.isError&&<p role="alert">读取失败，请先保存并审核本体。</p>}
 <div className="flex flex-wrap gap-2"><select aria-label="实体标识" className={control} value={entity} onChange={e=>{setEntity(e.target.value);setFeatures(v=>v.filter(f=>f!==e.target.value));if(label===e.target.value)setLabel("");reset()}}><option value="">选择实体标识</option>{fields.map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>
 {mode==="supervised"&&<select aria-label="标签" className={control} value={label} onChange={e=>{setLabel(e.target.value);setFeatures(v=>v.filter(f=>f!==e.target.value));reset()}}><option value="">选择真实标签</option>{fields.filter(f=>f.field_id!==entity).map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>}</div>
 {mode==="supervised"&&<textarea className={control+" w-full"} placeholder="标签定义、预测时点及窗口" value={definition} onChange={e=>{setDefinition(e.target.value);reset()}}/>}
 <div className="flex flex-wrap items-center gap-2"><span className="text-sm">输入特征 · 已选 {features.length}</span><input className={control+" ml-auto"} placeholder="搜索字段" value={search} onChange={e=>setSearch(e.target.value)}/><button className={control} onClick={()=>{setFeatures([]);reset()}}>清空</button></div>
 <div className="grid grid-cols-2 lg:grid-cols-4 gap-2 max-h-80 overflow-auto">{fields.filter(f=>f.field_id!==entity&&f.field_id!==label&&f.role!=="anchor"&&(f.label+" "+f.name).toLowerCase().includes(search.toLowerCase())).map(f=><label key={f.field_id} className="flex items-center gap-2 rounded border p-2 text-sm"><input type="checkbox" checked={features.includes(f.field_id)} onChange={e=>{setFeatures(v=>e.target.checked?[...v,f.field_id]:v.filter(x=>x!==f.field_id));reset()}}/><span>{f.label}<span className="block text-xs text-muted-foreground">{f.name}</span></span></label>)}</div>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>确认特征在预测时点已可用，已排除直接身份信息、未来结局及泄漏字段；标签真实且符合观察窗口。</label>
 </section>
 <section className="rounded-lg border p-4 space-y-3"><h2 className="font-semibold">3. 预览并生成</h2><input aria-label="训练比例" type="range" min="50" max="90" step="5" value={ratio} onChange={e=>setRatio(Number(e.target.value))}/><div className="flex h-3 overflow-hidden rounded"><div className="bg-blue-600" style={{width:ratio+"%"}}/><div className="bg-teal-600" style={{width:(100-ratio)/2+"%"}}/><div className="bg-muted-foreground flex-1"/></div><p className="text-sm">训练 {ratio}% · 验证 {(100-ratio)/2}% · 测试 {(100-ratio)/2}%（实际按实体数取整）</p></section>
 <section className="rounded-lg border p-4 space-y-3"><h2 className="font-semibold">检查数据与导出</h2><p className="text-sm text-muted-foreground">ZIP：三份 Parquet、特征字典、构建清单、质量报告。保留缺失掩码，不拟合归一化或填补参数。</p><button className={control+" disabled:opacity-40"} disabled={!ready||check.isPending||job.isPending} onClick={()=>check.mutate()}>{check.isPending?"正在检查…":"检查数据"}</button>
 {check.isError&&<p role="alert" className="text-sm text-destructive">{check.error.message}</p>}
 {report&&<div className="space-y-3"><div className="grid grid-cols-2 md:grid-cols-4 gap-2">{[["原始记录",report.source_rows],["有效实体",report.eligible_entities],["排除记录",Object.values(report.excluded).reduce((a,b)=>a+b,0)],["重复实体",report.duplicate_entities]].map(([title,n])=><div key={title} className="rounded bg-muted p-3"><div className="text-xs text-muted-foreground">{title}</div><div className="text-xl font-semibold">{n}</div></div>)}</div>
 {!report.ready&&<p role="alert" className="text-sm text-destructive">需要至少三个有效实体，且每个实体只能有一条有效基线记录。</p>}
 {report.ready&&<><p className="text-sm">训练 {report.counts.train} · 验证 {report.counts.validation} · 测试 {report.counts.test}</p><details><summary className="cursor-pointer text-sm">查看特征缺失率</summary>{Object.entries(report.missing_by_feature).sort((a,b)=>b[1]-a[1]).map(([id,n])=><div key={id} className="flex justify-between border-b py-2 text-sm"><span>{fields.find(f=>f.field_id===id)?.label??id}</span><span>{(100*n/report.eligible_entities).toFixed(1)}%</span></div>)}</details></>}
 </div>}
 <button className="rounded-md bg-primary px-4 py-2 text-sm text-primary-foreground disabled:opacity-40" disabled={!ready||!report?.ready||job.isPending||check.isPending} onClick={()=>job.mutate()}>{job.isPending?"正在构建…":"构建并下载"}</button>{job.isError&&<p role="alert" className="text-sm text-destructive">构建失败：{String(job.error.message)}。请检查重复实体、标签和字段配置。</p>}{job.isSuccess&&<p className="text-sm">已生成导出文件。</p>}</section>
 </div>
}
export function TrainingDatasetPage(){return <WorkspaceLayout title="训练数据集" description="选择训练目标，检查数据并生成训练集" toolbar={<WorkspaceScopeSelects/>}><DatasetSelector>{(p,d)=><Builder key={p+":"+d} projectId={p} datasetId={d}/>}</DatasetSelector></WorkspaceLayout>}

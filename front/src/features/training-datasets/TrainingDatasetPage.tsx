import { useState } from "react"
import { useQuery, useMutation } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
type Field={field_id:string;label:string;name:string;role:string}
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
 const query=useQuery({queryKey:[base,"config"],queryFn:async()=>(await apiClient.get<{fields:Field[]}>(base+"/config")).data})
 const fields=query.data?.fields??[]
 const job=useMutation({mutationFn:async()=>{
   const res=await apiClient.post(base+"/export",{mode,entity_field:entity,features,label:mode==="supervised"?label:null,label_definition:mode==="supervised"?definition:null,train_percent:ratio,baseline_confirmed:confirmed},{responseType:"blob"})
   const url=URL.createObjectURL(res.data);const a=document.createElement("a");a.href=url;a.download="training-dataset.zip";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 }})
 const reset=()=>setConfirmed(false)
 return <div className="space-y-4">
 <section className="rounded-lg border p-4 space-y-3">
 <h2 className="font-semibold">01 · 训练任务</h2>
 <div className="flex flex-wrap gap-2">{[["static","静态特征"],["self_supervised","自监督特征"],["supervised","监督学习"]].map(([id,title])=><button key={id} className={control+(mode===id?" ring-2 ring-primary":"")} onClick={()=>{setMode(id);setLabel("");reset()}}>{title}</button>)}</div>
 <p className="text-xs text-muted-foreground">基线单实体单记录导出；时序及状态转移待纵向数据校验。自监督掩码任务由训练端生成。</p>
 </section>
 <section className="rounded-lg border p-4 space-y-3">
 <h2 className="font-semibold">02 · 字段配置</h2>
 {query.isPending&&<p>读取已审核本体…</p>}{query.isError&&<p role="alert">读取失败，请先保存并审核本体。</p>}
 <div className="flex flex-wrap gap-2"><select aria-label="实体标识" className={control} value={entity} onChange={e=>{setEntity(e.target.value);setFeatures(v=>v.filter(f=>f!==e.target.value));if(label===e.target.value)setLabel("");reset()}}><option value="">选择实体标识</option>{fields.map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>
 {mode==="supervised"&&<select aria-label="标签" className={control} value={label} onChange={e=>{setLabel(e.target.value);setFeatures(v=>v.filter(f=>f!==e.target.value));reset()}}><option value="">选择真实标签</option>{fields.filter(f=>f.field_id!==entity).map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>}</div>
 {mode==="supervised"&&<textarea className={control+" w-full"} placeholder="标签定义、预测时点及窗口" value={definition} onChange={e=>{setDefinition(e.target.value);reset()}}/>}
 <p className="text-sm">输入特征 · 已选 {features.length} / {fields.length}</p>
 <div className="grid grid-cols-2 lg:grid-cols-4 gap-2 max-h-80 overflow-auto">{fields.filter(f=>f.field_id!==entity&&f.field_id!==label&&f.role!=="anchor").map(f=><label key={f.field_id} className="flex items-center gap-2 rounded border p-2 text-sm"><input type="checkbox" checked={features.includes(f.field_id)} onChange={e=>{setFeatures(v=>e.target.checked?[...v,f.field_id]:v.filter(x=>x!==f.field_id));reset()}}/><span>{f.label}<span className="block text-xs text-muted-foreground">{f.name}</span></span></label>)}</div>
 <label className="flex gap-2 text-sm"><input type="checkbox" checked={confirmed} onChange={e=>setConfirmed(e.target.checked)}/>确认特征在预测时点已可用，已排除直接身份信息、未来结局及泄漏字段；标签真实且符合观察窗口。</label>
 </section>
 <section className="rounded-lg border p-4 space-y-3"><h2 className="font-semibold">03 · 按实体划分</h2><input aria-label="训练比例" type="range" min="50" max="90" step="5" value={ratio} onChange={e=>setRatio(Number(e.target.value))}/><div className="flex h-3 overflow-hidden rounded"><div className="bg-blue-600" style={{width:ratio+"%"}}/><div className="bg-teal-600" style={{width:(100-ratio)/2+"%"}}/><div className="bg-muted-foreground flex-1"/></div><p className="text-sm">训练 {ratio}% · 验证 {(100-ratio)/2}% · 测试 {(100-ratio)/2}%（实际按实体数取整）</p></section>
 <section className="rounded-lg border p-4 space-y-3"><h2 className="font-semibold">04 · 构建与导出</h2><p className="text-sm text-muted-foreground">ZIP：三份 Parquet、特征字典、构建清单、质量报告。保留缺失掩码，不拟合归一化或填补参数。</p><button className={control+" disabled:opacity-40"} disabled={!entity||!features.length||!confirmed||job.isPending||(mode==="supervised"&&(!label||!definition.trim()))} onClick={()=>job.mutate()}>{job.isPending?"正在构建…":"构建并下载"}</button>{job.isError&&<p role="alert" className="text-sm text-destructive">构建失败：{String(job.error.message)}。请检查重复实体、标签和字段配置。</p>}{job.isSuccess&&<p className="text-sm">已生成导出文件。</p>}</section>
 </div>
}
export function TrainingDatasetPage(){return <WorkspaceLayout title="训练数据集" description="Training Dataset Builder"><DatasetSelector>{(p,d)=><Builder key={p+":"+d} projectId={p} datasetId={d}/>}</DatasetSelector></WorkspaceLayout>}

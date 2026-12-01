import {useState} from "react"
import {useQuery,useMutation} from "@tanstack/react-query"
import {apiClient} from "@/api/client"
import {Button} from "@/components/ui/button"

type Field = {field_id:string;name:string;business_name:string;description:string;suggested:string}
type Asset = {id:string;name:string;rows:number;columns:number}
type Source = {updated_at:string|null;fields:Field[];assets:Asset[]}
type Preview = {rows:number;columns:number;source_rows:number}
const ops = [["keep","保留原值"],["trim","去除首尾空格"],["integer","整数转换"],["decimal","数值转换"],["date","日期转换"],["redact","完全遮盖"]]
export function SemanticProduction({projectId,datasetId}:{projectId:string;datasetId:string}){
 const url="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/semantic-production"
 const source=useQuery({queryKey:["semantic-production",projectId,datasetId],queryFn:async()=>(await apiClient.get<Source>(url)).data})
 return <section className="border rounded-lg p-4 space-y-3">
 <h2 className="font-semibold">数据治理与数据集构建</h2>
 {source.isPending?<p>读取已审核字段…</p>:source.isError?<p role="alert">{source.error.message}</p>:<Builder key={source.data.updated_at??"empty"} source={source.data} url={url} refresh={()=>{void source.refetch()}}/>}
 </section>
}
function Builder({source,url,refresh}:{source:Source;url:string;refresh:()=>void}){
 const [name,setName]=useState("标准化数据集")
 const [selected,setSelected]=useState<Record<string,string>>(()=>Object.fromEntries(source.fields.map(f=>[f.field_id,"keep"])))
 const [filter,setFilter]=useState("")
 const [previewKey,setPreviewKey]=useState("")
 const [downloadError,setDownloadError]=useState("")
 const plan={name,updated_at:source.updated_at,columns:source.fields.filter(f=>selected[f.field_id]!==undefined).map(f=>({field_id:f.field_id,operation:selected[f.field_id]})),drop_empty_field:filter||null}
 const key=JSON.stringify(plan)
 const preview=useMutation({mutationFn:async()=>(await apiClient.post<Preview>(url+"/preview",plan)).data,onSuccess:()=>setPreviewKey(key)})
 const publish=useMutation({mutationFn:async()=>(await apiClient.post<Asset>(url+"/publish",plan)).data,onSuccess:()=>refresh()})
 const busy=preview.isPending||publish.isPending
 const valid=!!source.updated_at&&!!name.trim()&&plan.columns.length>0
 async function download(id:string){
  setDownloadError("")
  try{
   const response=await apiClient.get<Blob>(url+"/assets/"+id+"/download",{responseType:"blob"})
   const href=URL.createObjectURL(response.data)
   const a=document.createElement("a");a.href=href;a.download=id+".parquet";a.click();setTimeout(()=>URL.revokeObjectURL(href),1000)
  }catch(e){setDownloadError(e instanceof Error?e.message:"下载失败")}
 }
 return <div className="space-y-3">
 <p className="text-sm text-muted-foreground">仅使用已保存、已确认的字段。默认保留原值，转换失败时停止生产，不自动删除异常数据。</p>
 {!source.fields.length&&<p>请先完成字段审核并保存。</p>}
 <fieldset disabled={busy} className="space-y-3">
 <label className="block text-sm">数据集名称<input className="block w-full border rounded p-2 bg-background" value={name} onChange={e=>setName(e.target.value)}/></label>
 <div className="flex gap-2"><Button variant="outline" onClick={()=>setSelected(Object.fromEntries(source.fields.map(f=>[f.field_id,f.suggested])))}>应用类型转换建议</Button><Button variant="outline" onClick={()=>{setSelected(Object.fromEntries(source.fields.map(f=>[f.field_id,"keep"])));setFilter("")}}>全部保留原值</Button></div>
 <div className="max-h-96 overflow-auto"><table className="w-full text-sm"><thead><tr><th>选择</th><th>原始字段</th><th>业务名称</th><th>治理操作</th></tr></thead><tbody>{source.fields.map(f=><tr key={f.field_id} className="border-t"><td><input type="checkbox" aria-label={f.name} checked={selected[f.field_id]!==undefined} onChange={e=>{const next={...selected};if(e.target.checked)next[f.field_id]="keep";else{delete next[f.field_id];if(filter===f.field_id)setFilter("")}setSelected(next)}}/></td><td>{f.name}</td><td title={f.description}>{f.business_name}</td><td><select className="border rounded bg-background p-1" disabled={selected[f.field_id]===undefined} value={selected[f.field_id]??"keep"} onChange={e=>setSelected({...selected,[f.field_id]:e.target.value})}>{ops.map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></td></tr>)}</tbody></table></div>
 <label className="block text-sm">记录筛选（可选）<select className="block border rounded bg-background p-2" value={filter} onChange={e=>setFilter(e.target.value)}><option value="">保留全部记录</option>{source.fields.filter(f=>selected[f.field_id]!==undefined).map(f=><option key={f.field_id} value={f.field_id}>{f.business_name} 非空</option>)}</select></label>
 <div className="flex gap-2"><Button variant="outline" disabled={!valid||busy} onClick={()=>preview.mutate()}>执行预览</Button><Button disabled={!valid||busy||previewKey!==key||!preview.isSuccess} onClick={()=>{if(window.confirm("确认生成 Parquet 数据集？请确保敏感字段已按授权处理。"))publish.mutate()}}>生成数据集</Button></div>
 </fieldset>
 {preview.isSuccess&&previewKey===key&&<p className="text-sm">预览：{preview.data.rows} 行 × {preview.data.columns} 列；原始 {preview.data.source_rows} 行</p>}
 {(preview.isError||publish.isError)&&<p role="alert" className="text-destructive">{preview.error?.message||publish.error?.message}</p>}
 <h3 className="font-medium">已生成数据集</h3>
 {source.assets.map(a=><div key={a.id} className="flex items-center justify-between border rounded p-2"><span>{a.name} · {a.rows} 行 × {a.columns} 列</span><Button variant="outline" onClick={()=>void download(a.id)}>下载 Parquet</Button></div>)}
 {downloadError&&<p role="alert">{downloadError}</p>}
 </div>
}

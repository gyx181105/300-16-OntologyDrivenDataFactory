import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
type Field = {field_id:string;label:string;role:string}
type RecordRow = {field_id:string;label:string;kind:string;value:string|number|boolean;date:string|null;anchor_date:string|null;relative_day:number|null;phase:string|null;quality:string;source_row:number}
type Timeline = {entity_id:string;origin:string|null;anchor_ambiguous:boolean;records:RecordRow[]}
const selectClass="h-9 rounded-md border bg-background px-2 text-sm"
function Panel({projectId,datasetId}:{projectId:string;datasetId:string}){
  const base="/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/timeline"
  const [field,setField]=useState("")
  const [entity,setEntity]=useState("")
  const [anchor,setAnchor]=useState("")
  const [search,setSearch]=useState("")
  const [offset,setOffset]=useState(0)
  const [state,setState]=useState("")
  const config=useQuery({queryKey:[base,"config"],queryFn:async()=>(await apiClient.get<{fields:Field[]}>(base+"/config")).data})
  const fields=config.data?.fields??[]
  const entities=useQuery({queryKey:[base,"entities",field,search,offset],enabled:!!field,queryFn:async()=>(await apiClient.post<{items:string[];total:number}>(base+"/entities",{entity_field:field,search,offset})).data})
  const data=useQuery({queryKey:[base,"records",field,entity,anchor,state],enabled:!!field&&!!entity,queryFn:async()=>(await apiClient.post<Timeline>(base+"/records",{entity_field:field,entity_id:entity,anchor_field:anchor||null,state_fields:state?[state]:[]})).data})
  const rows=data.data?.records??[]
  const dated=rows.filter(r=>r.date!==null)
  const dates=dated.map(r=>Date.parse(r.date!))
  const lo=Math.min(...dates), hi=Math.max(...dates)
  const x=(d:string)=>40+(Date.parse(d)-lo)/Math.max(1,hi-lo)*720
  function download(){
    if(!data.data)return
    const url=URL.createObjectURL(new Blob([JSON.stringify(data.data,null,2)],{type:"application/json"}))
    const a=document.createElement("a");a.href=url;a.download="entity-timeline.json";a.click();URL.revokeObjectURL(url)
  }
  return <div className="space-y-4">
    <div className="rounded-lg border p-4 space-y-3">
      <div className="text-sm text-muted-foreground">仅使用已确认字段。请明确选择实体标识及时间基准。</div>
      {config.isError&&<p role="alert">无法读取本体，请先生成并审核本体。</p>}
      {config.isSuccess&&!fields.length&&<p>暂无已确认字段。</p>}
      <div className="flex flex-wrap gap-2">
        <select className={selectClass} value={field} onChange={e=>{setField(e.target.value);setEntity("");setOffset(0)}}><option value="">实体 ID 字段</option>{fields.map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>
        <input className={selectClass} placeholder="搜索实体" value={search} onChange={e=>{setSearch(e.target.value);setOffset(0);setEntity("")}}/>
        <select className={selectClass} value={entity} onChange={e=>setEntity(e.target.value)}><option value="">选择实体</option>{entities.data?.items.map(id=><option key={id}>{id}</option>)}</select>
        <button disabled={offset===0} onClick={()=>{setOffset(Math.max(0,offset-100));setEntity("")}}>上一页</button>
        <button disabled={offset+100>=(entities.data?.total??0)} onClick={()=>{setOffset(offset+100);setEntity("")}}>下一页</button>
        <select className={selectClass} value={anchor} onChange={e=>setAnchor(e.target.value)}><option value="">绝对日期</option>{fields.filter(f=>f.role==="anchor").map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>
        <select className={selectClass} value={state} onChange={e=>setState(e.target.value)}><option value="">不指定状态字段</option>{fields.filter(f=>f.role==="timed").map(f=><option key={f.field_id} value={f.field_id}>{f.label}</option>)}</select>
      </div>
      {entities.isError&&<p role="alert">实体列表读取失败。</p>}
    </div>
    {data.isFetching&&<p>正在读取实体时间序列…</p>}
    {data.isError&&<p role="alert">时间轴读取失败，请检查字段和数据规模。</p>}
    {data.data&&<div className="rounded-lg border p-4 space-y-4">
      <div className="flex justify-between"><div><h2 className="font-semibold">Entity Timeline · {entity}</h2><p className="text-xs text-muted-foreground">{rows.length} 条记录 · {data.data.origin??"未确定相对时间基准"}</p></div><button className="rounded border px-3 text-sm" onClick={download}>导出 JSON</button></div>
      {data.data.anchor_ambiguous&&<p>存在多个锚点日期，未自动选择 T₀。</p>}
      {dated.length>0?<svg viewBox="0 0 800 110" className="w-full"><line x1="40" x2="760" y1="50" y2="50" stroke="currentColor" opacity=".3"/>{dated.map((r,i)=><g key={i}><circle cx={x(r.date!)} cy="50" r="5" fill="currentColor"/><title>{r.label} {r.date}</title><text x={x(r.date!)} y={i%2?30:80} fontSize="10" textAnchor="middle" fill="currentColor">{r.relative_day===null?r.date:"D"+r.relative_day}</text></g>)}</svg>:<p className="text-sm">没有明确日期的事件。</p>}
      <p className="text-xs text-muted-foreground">阶段性观测和状态保留原始值及参考锚点，不将参考日期冒充采集日期。</p>
      <div className="overflow-auto"><table className="w-full text-left text-sm"><thead><tr>{["字段","类别","日期","相对日","阶段","参考日期","值"].map(h=><th key={h} className="border-b p-2">{h}</th>)}</tr></thead><tbody>{rows.map((r,i)=><tr key={i} className="border-b"><td className="p-2">{r.label}</td><td>{r.kind}</td><td>{r.date??"—"}</td><td>{r.relative_day??"—"}</td><td>{r.phase??"—"}</td><td>{r.anchor_date??"—"}</td><td>{String(r.value)}</td></tr>)}</tbody></table></div>
    </div>}
  </div>
}
export function TimelinePage(){return <WorkspaceLayout title="实体时间轴" description="Entity Timeline"><DatasetSelector>{(p,d)=><Panel key={p+":"+d} projectId={p} datasetId={d}/>}</DatasetSelector></WorkspaceLayout>}

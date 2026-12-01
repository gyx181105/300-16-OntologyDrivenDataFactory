import { useState } from "react"
import { useMutation } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"

type Result = {
  sampled_rows: number
  total_rows: number
  fields: {field_id:string;name:string;physical_type:string}[]
  draft: {
    concepts: {concept_id:string;label:string;description:string}[]
    mappings: {field_id:string;concept_id:string|null;description:string}[]
    relations: {subject:string;predicate:string;object:string}[]
    rules: {concept_id:string;description:string}[]
  }
}

export function TableOntologyPanel({projectId,datasetId}:{projectId:string;datasetId:string}) {
  const [limit,setLimit]=useState(20)
  const run=useMutation({mutationFn:async()=>(await apiClient.post<Result>(
    "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/table-ontology",
    {sample_limit:limit},{timeout:300000})).data})
  const result=run.data
  const label=(id:string|null)=>result?.draft.concepts.find(c=>c.concept_id===id)?.label??id??"未确定"
  return <section className="space-y-4">
    <div className="rounded-lg border p-4 space-y-3">
      <h2 className="font-semibold">整表本体生成</h2>
      <p className="text-sm text-muted-foreground">全部字段 + 少量样本 → 本地大模型 → 本体草案。无需向量检索。</p>
      <div className="flex flex-wrap items-center gap-3">
        <label className="text-sm">抽样行数 <input type="number" min={1} max={100} value={limit} disabled={run.isPending} onChange={e=>setLimit(Number(e.target.value))} className="w-20 rounded border bg-background p-2"/></label>
        <Button disabled={run.isPending||!Number.isInteger(limit)||limit<1||limit>100} onClick={()=>run.mutate()}>{run.isPending?"正在生成本体…":"生成本体"}</Button>
      </div>
      {run.isError&&<p role="alert" className="text-sm text-destructive">{run.error.message}</p>}
      <p className="text-xs text-muted-foreground">当前仅支持本地语义模型。生成结果为待审核草案，尚未保存。</p>
    </div>
    {result&&!run.isPending&&!run.isError&&<>
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[["抽样行数",result.sampled_rows+" / "+result.total_rows],["字段",result.fields.length],["概念",result.draft.concepts.length],["关系",result.draft.relations.length]].map(([name,value])=><div key={name} className="rounded border p-3"><div className="text-xs text-muted-foreground">{name}</div><div className="text-xl font-semibold">{value}</div></div>)}
      </div>
      <div className="rounded border overflow-auto"><h3 className="p-3 font-medium">字段映射</h3><table className="w-full text-sm"><thead className="bg-muted"><tr>{["原始字段","推断类型","业务概念","语义说明"].map(h=><th key={h} className="p-2 text-left">{h}</th>)}</tr></thead><tbody>{result.fields.map(f=>{const m=result.draft.mappings.find(x=>x.field_id===f.field_id);return <tr key={f.field_id} className="border-t"><td className="p-2">{f.name}</td><td className="p-2">{f.physical_type}</td><td className="p-2">{label(m?.concept_id??null)}</td><td className="p-2">{m?.description}</td></tr>})}</tbody></table></div>
      <div className="rounded border p-4 space-y-2"><h3 className="font-medium">Class · 概念</h3>{result.draft.concepts.map(c=><div key={c.concept_id} className="border-t pt-2 text-sm"><strong>{c.label}</strong><p className="text-muted-foreground">{c.description}</p></div>)}</div>
      <div className="rounded border p-4 space-y-2"><h3 className="font-medium">Relation · 关系</h3>{result.draft.relations.length===0&&<p className="text-sm text-muted-foreground">暂无关系</p>}{result.draft.relations.map((r,i)=><div key={i} className="border-t pt-2 text-sm">{label(r.subject)} → {r.predicate} → {label(r.object)}</div>)}</div>
      <div className="rounded border p-4 space-y-2"><h3 className="font-medium">Rule · 规则</h3>{result.draft.rules.length===0&&<p className="text-sm text-muted-foreground">暂无有依据的规则</p>}{result.draft.rules.map((r,i)=><div key={i} className="border-t pt-2 text-sm">{label(r.concept_id)}：{r.description}</div>)}</div>
    </>}
  </section>
}

import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"

type Candidate = {
  field_id: string
  kind: string
  phase: string | null
  evidence: { sample_count: number; parseable_dates: number }
}

export function TemporalProfile({projectId,datasetId,fields}:{
  projectId:string;datasetId:string;fields:{field_id:string;name:string}[]
}) {
  const query = useQuery({
    queryKey:["temporal-profile",projectId,datasetId],
    enabled:false,
    queryFn:async()=> (await apiClient.get<{fields:Candidate[]}>(
      "/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/temporal/profile"
    )).data,
  })
  const names = new Map(fields.map(f=>[f.field_id,f.name]))
  const candidates = query.data?.fields.filter(f=>f.kind!=="unknown") ?? []
  return <section className="rounded-lg border p-4 space-y-3">
    <div className="flex items-center justify-between gap-3">
      <div><h3 className="font-semibold">时间语义分析</h3>
      <p className="text-sm text-muted-foreground">基于已保存本体字段及代表值识别候选项，不自动确认时间关联。</p></div>
      <Button variant="outline" disabled={query.isFetching} onClick={()=>void query.refetch()}>{query.isFetching?"分析中…":"分析时间字段"}</Button>
    </div>
    {query.isError&&<p role="alert" className="text-sm text-destructive">{query.error.message}</p>}
    {query.data&&!query.isError&&<>
      <p className="text-sm">总字段 {query.data.fields.length} · 时间候选 {candidates.filter(f=>f.kind==="time").length} · 阶段观测候选 {candidates.filter(f=>f.kind==="observation").length}</p>
      <div className="max-h-80 overflow-auto"><table className="w-full text-sm text-left">
        <thead><tr><th>字段</th><th>类型</th><th>阶段</th><th>日期样本</th></tr></thead>
        <tbody>{candidates.map(f=><tr key={f.field_id} className="border-t"><td className="py-2">{names.get(f.field_id)??f.field_id}</td><td>{f.kind==="time"?"时间":"观测"}</td><td>{f.phase??"—"}</td><td>{f.evidence.parseable_dates}/{f.evidence.sample_count}</td></tr>)}</tbody>
      </table></div>
      {candidates.length===0&&<p className="text-sm text-muted-foreground">未发现明确候选；不代表原始数据不存在时间信息。</p>}
    </>}
  </section>
}

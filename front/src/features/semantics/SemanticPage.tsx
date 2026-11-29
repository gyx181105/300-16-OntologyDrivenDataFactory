import { useState } from "react"
import type { ColumnDef } from "@tanstack/react-table"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { DataTable } from "@/components/data-table/DataTable"
import { ConfidenceScore } from "@/components/common/ConfidenceScore"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { useSemantics } from "@/hooks/use-semantics"
import { SemanticInspector } from "./SemanticInspector"
import type { SemanticResult } from "@/types/semantic"
const columns: ColumnDef<SemanticResult>[] = [{accessorKey:"name",header:"字段名称"},{accessorKey:"kind",header:"USTS 类型"},{id:"score",accessorFn:r=>r.candidates[0]?.score,header:"候选分数",cell:c=><ConfidenceScore score={c.row.original.candidates[0]?.score}/>},{id:"review",accessorFn:r=>r.review_required?"待审核":"无需审核",header:"审核要求"}]
function Results({projectId,datasetId}:{projectId:string;datasetId:string}) {
 const q=useSemantics(projectId,datasetId)
 const [selected,setSelected]=useState<number|null>(null)
 if(q.isPending)return <LoadingState label="计算语义识别"/>
 if(q.isError)return <ErrorState error={q.error} onRetry={()=>void q.refetch()}/>
 return <div className="space-y-3"><p className="text-sm text-muted-foreground">样本 {q.data.sampled_rows} 行 · {q.data.truncated?"前缀采样":"全量行"} · 启发式分数，非概率；识别结果为待审核建议。</p><div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_280px]"><DataTable data={q.data.fields} columns={columns} getRowId={r=>String(r.ordinal)} onSelect={r=>setSelected(r.ordinal)}/><aside className="rounded border p-4"><SemanticInspector field={q.data.fields.find(r=>r.ordinal===selected)??null}/></aside></div></div>
}
export function SemanticPage(){return <WorkspaceLayout title="语义识别" description="USTS 字段识别与证据分析"><DatasetSelector>{(projectId,datasetId)=><Results key={datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

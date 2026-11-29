import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { useContextGraph } from "@/hooks/use-semantics"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { ContextGraph } from "./ContextGraph"
function Graph({projectId,datasetId}:{projectId:string;datasetId:string}) {
 const q=useContextGraph(projectId,datasetId)
 if(q.isPending)return <LoadingState label="构建字段上下文图谱"/>
 if(q.isError)return <ErrorState error={q.error} onRetry={()=>void q.refetch()}/>
 return <div className="space-y-3"><p className="text-sm">全图：{q.data.nodes.length} 节点 · {q.data.edges.length} 边</p><ContextGraph graph={q.data}/></div>
}
export function ContextGraphPage(){return <WorkspaceLayout title="字段关系图谱" description="FCG · 稀疏结构上下文"><DatasetSelector>{(projectId,datasetId)=><Graph key={datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

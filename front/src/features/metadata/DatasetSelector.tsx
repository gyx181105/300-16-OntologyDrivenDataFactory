import { type ReactNode } from "react"
import { Link } from "react-router-dom"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
export function DatasetSelector({children}:{children:(projectId:string,datasetId:string)=>ReactNode}){
 const projects=useProjects()
 const selected=useWorkspaceStore(s=>s.projectId)
 const dataset=useWorkspaceStore(s=>s.datasetId)
 const projectId=projects.data?.some(p=>p.id===selected)?selected:""
 const datasets=useDatasets(projectId)
 const datasetId=datasets.data?.some(d=>d.id===dataset)?dataset:""
 if(projects.isError)return <ErrorState error={projects.error} onRetry={()=>void projects.refetch()}/>
 if(projects.isPending)return <LoadingState/>
 if(projectId&&datasets.isError)return <ErrorState error={datasets.error} onRetry={()=>void datasets.refetch()}/>
 if(projectId&&datasets.isPending)return <LoadingState/>
 return projectId&&datasetId?<div key={projectId+":"+datasetId}>{children(projectId,datasetId)}</div>:<div className="rounded-lg border p-6 space-y-3"><h2 className="font-medium">请选择工作数据集</h2><p className="text-sm text-muted-foreground">在页面顶部选择项目与数据集，之后切换业务页面无需重复选择。</p><Link to="/datasets" className="text-sm underline">前往数据集管理 / 导入 CSV</Link></div>
}

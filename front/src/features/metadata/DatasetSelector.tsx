import { useState, type ReactNode } from "react"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
export function DatasetSelector({ children }: { children: (projectId: string, datasetId: string) => ReactNode }) {
  const projects = useProjects()
  const selected = useWorkspaceStore(s => s.projectId)
  const selectProject = useWorkspaceStore(s => s.selectProject)
  const projectId = projects.data?.some(p => p.id === selected) ? selected : ""
  const datasets = useDatasets(projectId)
  const [selection, setSelection] = useState({ projectId: "", datasetId: "" })
  const datasetId = selection.projectId === projectId && datasets.data?.some(d => d.id === selection.datasetId) ? selection.datasetId : ""
  return <div className="space-y-4"><div className="flex flex-wrap gap-3"><label className="text-sm">项目 <select className="rounded border bg-background p-2" value={projectId} onChange={e => { selectProject(e.target.value); setSelection({projectId: "", datasetId: ""}) }}><option value="">请选择</option>{projects.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label><label className="text-sm">数据集 <select className="rounded border bg-background p-2" value={datasetId} disabled={!projectId} onChange={e => setSelection({projectId, datasetId:e.target.value})}><option value="">请选择</option>{datasets.data?.map(d => <option key={d.id} value={d.id}>{d.name}</option>)}</select></label></div>{projects.isError ? <ErrorState error={projects.error} onRetry={() => void projects.refetch()} /> : datasets.isError ? <ErrorState error={datasets.error} onRetry={() => void datasets.refetch()} /> : projects.isPending || (projectId && datasets.isPending) ? <LoadingState /> : datasetId ? children(projectId,datasetId) : <p className="text-sm text-muted-foreground">请选择项目和数据集。</p>}</div>
}

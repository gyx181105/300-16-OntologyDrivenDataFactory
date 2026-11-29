import { useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets, useUploadDataset } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"

function ProjectDatasets({ projectId }: { projectId: string }) {
  const query = useDatasets(projectId)
  const upload = useUploadDataset()
  const [name, setName] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [inputKey, setInputKey] = useState(0)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || !name.trim() || upload.isPending) return
    try {
      await upload.mutateAsync({ projectId, name: name.trim(), file })
      setName(""); setFile(null); setInputKey(k => k + 1)
    } catch { /* mutation state renders the error */ }
  }
  return <div className="space-y-4">
    <form onSubmit={submit} className="space-y-3 rounded-md border p-4">
      <h2 className="font-medium">导入 CSV 数据集</h2>
      <p className="text-xs text-muted-foreground">仅限 CSV，最大 8 MiB。研发环境请使用合成或脱敏数据。</p>
      <div className="grid gap-3 sm:grid-cols-2">
        <div className="space-y-2"><Label htmlFor="dataset-name">数据集名称</Label><Input id="dataset-name" required maxLength={200} value={name} disabled={upload.isPending} onChange={e => setName(e.target.value)} /></div>
        <div className="space-y-2"><Label htmlFor="dataset-file">CSV 文件</Label><Input key={inputKey} id="dataset-file" type="file" accept=".csv,text/csv" required disabled={upload.isPending} onChange={e => setFile(e.target.files?.[0] ?? null)} /></div>
      </div>
      <Button type="submit" disabled={!file || !name.trim() || upload.isPending}>{upload.isPending ? "导入中…" : "导入数据集"}</Button>
      {upload.isError && <ErrorState error={upload.error} />}
      {upload.isSuccess && <p role="status" className="text-sm text-success">导入成功</p>}
    </form>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : !query.data?.length ? <EmptyState title="暂无数据集" description="上传 CSV 开始建立数据资产。" /> : <div className="overflow-x-auto rounded-md border"><table className="odge-table w-full text-left text-sm"><thead><tr><th className="p-3">数据集名称</th><th className="p-3">行数</th><th className="p-3">字段数</th></tr></thead><tbody>{query.data.map(d => <tr key={d.id} className="border-t"><td className="p-3">{d.name}</td><td className="p-3 tabular-nums">{d.row_count.toLocaleString()}</td><td className="p-3 tabular-nums">{d.field_count.toLocaleString()}</td></tr>)}</tbody></table></div>}
  </div>
}
export function DatasetsPage() {
  const projects = useProjects()
  const selected = useWorkspaceStore(s => s.projectId)
  const selectProject = useWorkspaceStore(s => s.selectProject)
  const projectId = projects.data?.some(p => p.id === selected) ? selected : ""
  return <WorkspaceLayout title="数据资产" description="项目数据集与原始数据快照" toolbar={<label className="flex items-center gap-2 text-sm">当前项目<select className="max-w-64 rounded-md border bg-background p-2" value={projectId} onChange={e => selectProject(e.target.value)}><option value="">请选择项目</option>{projects.data?.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>}>
    {projects.isPending ? <LoadingState /> : projects.isError ? <ErrorState error={projects.error} onRetry={() => void projects.refetch()} /> : !projectId ? <EmptyState title="请选择项目" action={<Link to="/projects" className="underline">前往项目管理</Link>} /> : <ProjectDatasets key={projectId} projectId={projectId} />}
  </WorkspaceLayout>
}

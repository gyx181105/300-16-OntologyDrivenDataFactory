import { useState } from "react"
import { Link } from "react-router-dom"
import { useProjects } from "@/hooks/use-projects"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { CreateProjectDialog } from "./CreateProjectDialog"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Input } from "@/components/ui/input"
export function ProjectsPage() {
  const query = useProjects()
  const projectId = useWorkspaceStore(s => s.projectId)
  const selectProject = useWorkspaceStore(s => s.selectProject)
  const [search, setSearch] = useState("")
  const rows = (query.data ?? []).filter(p => (p.name + " " + p.code).toLowerCase().includes(search.trim().toLowerCase()))
  return <WorkspaceLayout title="项目管理" description="管理治理项目与项目资源" actions={<CreateProjectDialog />} toolbar={<Input aria-label="搜索项目" placeholder="搜索名称或编码" className="max-w-xs" value={search} onChange={e => setSearch(e.target.value)} />}>
    {query.isPending ? <LoadingState /> : query.isError ? <ErrorState error={query.error} onRetry={() => void query.refetch()} /> : rows.length === 0 ? <EmptyState title={search ? "没有匹配项目" : "暂无项目"} /> : <div className="overflow-x-auto rounded-md border"><table className="odge-table w-full text-left text-sm"><thead><tr><th className="p-3">项目名称</th><th className="p-3">编码</th><th className="p-3">状态</th><th className="p-3">操作</th></tr></thead><tbody>{rows.map(p => <tr key={p.id} className="border-t"><td className="p-3">{p.name}</td><td className="p-3 font-mono">{p.code}</td><td className="p-3">{p.status}</td><td className="p-3"><Link to="/datasets" onClick={() => selectProject(p.id)} className="text-sm underline underline-offset-4">{projectId === p.id ? "当前项目 · 数据集" : "进入项目"}</Link></td></tr>)}</tbody></table></div>}
  </WorkspaceLayout>
}

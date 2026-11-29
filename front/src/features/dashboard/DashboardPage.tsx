import { Link } from "react-router-dom"
import { useSystemInfo } from "@/hooks/use-system"
import { useProjects } from "@/hooks/use-projects"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
export function DashboardPage() {
  const system = useSystemInfo()
  const projects = useProjects()
  return <WorkspaceLayout title="工作台" description="ODGE · 数据治理工作空间">
    <div className="grid gap-3 sm:grid-cols-3">
      {[
        ["项目数量", projects.data?.length.toLocaleString() ?? "—"],
        ["应用版本", system.data?.application.version ?? "—"],
        ["应用就绪状态", system.data ? (system.data.status.ready ? "就绪" : "未就绪") : "—"],
      ].map(([label, value]) => <div key={label} className="rounded-md border bg-card p-4"><p className="text-xs text-muted-foreground">{label}</p><p className="mt-2 text-2xl font-semibold tabular-nums">{value}</p></div>)}
    </div>
    <div className="mt-4 space-y-3">
      {system.isPending && <LoadingState label="读取系统信息" />}
      {system.isError && <ErrorState error={system.error} onRetry={() => void system.refetch()} />}
      {projects.isError && <ErrorState error={projects.error} onRetry={() => void projects.refetch()} />}
      {system.data && <div className="rounded-md border p-4 text-sm">运行环境：{system.data.application.environment}<p className="mt-1 text-muted-foreground">就绪状态不代表所有算法服务已初始化。</p></div>}
      <div className="flex gap-3"><Link className="rounded-md border px-4 py-2 text-sm hover:bg-accent" to="/projects">管理项目</Link><Link className="rounded-md border px-4 py-2 text-sm hover:bg-accent" to="/datasets">查看数据资产</Link></div>
    </div>
  </WorkspaceLayout>
}

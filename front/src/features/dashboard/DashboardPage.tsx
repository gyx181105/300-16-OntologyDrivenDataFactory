import { useMemo, useState } from "react"
import { Link, useNavigate } from "react-router-dom"
import { useQueries } from "@tanstack/react-query"
import { ArrowRight, FolderKanban } from "lucide-react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { CreateProjectDialog } from "@/features/projects/CreateProjectDialog"
import { useProjects } from "@/hooks/use-projects"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { listDatasets } from "@/api/datasets"
import { queryKeys } from "@/api/query-keys"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Input } from "@/components/ui/input"
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  CatalogViewToggle,
  type CatalogView,
} from "@/components/catalog/CatalogViewToggle"
import type { Project } from "@/types/api"
import { cn } from "@/lib/utils"

export function DashboardPage() {
  const navigate = useNavigate()
  const query = useProjects()
  const selectProject = useWorkspaceStore((s) => s.selectProject)
  const currentId = useWorkspaceStore((s) => s.projectId)
  const [search, setSearch] = useState("")
  const [view, setView] = useState<CatalogView>("card")

  const rows = useMemo(() => {
    const q = search.trim().toLowerCase()
    return (query.data ?? []).filter(
      (p) => !q || (p.name + " " + p.code).toLowerCase().includes(q),
    )
  }, [query.data, search])

  const counts = useQueries({
    queries: rows.map((p) => ({
      queryKey: queryKeys.datasets.byProject(p.id),
      queryFn: ({ signal }: { signal?: AbortSignal }) =>
        listDatasets(p.id, signal),
      staleTime: 60_000,
      enabled: !!query.data,
    })),
  })

  const countById = useMemo(() => {
    const map = new Map<string, number | null>()
    rows.forEach((p, i) => {
      const c = counts[i]
      map.set(
        p.id,
        c?.isSuccess ? (c.data?.length ?? 0) : c?.isPending ? null : 0,
      )
    })
    return map
  }, [rows, counts])

  function openProject(project: Project) {
    selectProject(project.id)
    void navigate("/projects/" + encodeURIComponent(project.id))
  }

  return (
    <WorkspaceLayout
      title="工作台"
      description="选择项目进入数据集与生产进度。"
      actions={<CreateProjectDialog />}
      toolbar={
        <div className="flex w-full flex-wrap items-center gap-2">
          <Input
            aria-label="搜索项目"
            placeholder="搜索名称或编码"
            className="max-w-xs"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <CatalogViewToggle value={view} onChange={setView} className="ml-auto" />
        </div>
      }
    >
      {query.isPending ? (
        <LoadingState label="读取项目列表" />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : rows.length === 0 ? (
        <EmptyState title={search ? "没有匹配项目" : "暂无项目"} />
      ) : view === "card" ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {rows.map((p) => {
            const n = countById.get(p.id)
            return (
              <button
                key={p.id}
                type="button"
                onClick={() => openProject(p)}
                className="text-left"
              >
                <Card
                  className={cn(
                    "h-full transition-colors hover:bg-muted/30",
                    currentId === p.id && "ring-1 ring-foreground/30",
                  )}
                >
                  <CardHeader>
                    <div className="flex items-start gap-2">
                      <FolderKanban
                        size={18}
                        className="mt-0.5 shrink-0 text-muted-foreground"
                      />
                      <div className="min-w-0">
                        <CardTitle className="truncate">{p.name}</CardTitle>
                        <CardDescription className="font-mono">
                          {p.code}
                        </CardDescription>
                      </div>
                    </div>
                  </CardHeader>
                  <CardContent className="text-sm text-muted-foreground">
                    状态 {p.status}
                    {" · "}
                    {n == null ? "数据集…" : `数据集 ${n}`}
                  </CardContent>
                  <CardFooter className="justify-between text-sm font-medium">
                    进入项目
                    <ArrowRight size={14} className="opacity-60" />
                  </CardFooter>
                </Card>
              </button>
            )
          })}
        </div>
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <table className="odge-table w-full text-left text-sm">
            <thead>
              <tr>
                <th className="p-3">项目名称</th>
                <th className="p-3">编码</th>
                <th className="p-3">状态</th>
                <th className="p-3">数据集</th>
                <th className="p-3">操作</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((p) => {
                const n = countById.get(p.id)
                return (
                  <tr key={p.id} className="border-t">
                    <td className="p-3">{p.name}</td>
                    <td className="p-3 font-mono">{p.code}</td>
                    <td className="p-3">{p.status}</td>
                    <td className="p-3 tabular-nums">
                      {n == null ? "…" : n}
                    </td>
                    <td className="p-3">
                      <Link
                        to={"/projects/" + encodeURIComponent(p.id)}
                        onClick={() => selectProject(p.id)}
                        className="inline-flex items-center gap-1 underline underline-offset-4"
                      >
                        进入
                        <ArrowRight size={13} />
                      </Link>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}
    </WorkspaceLayout>
  )
}

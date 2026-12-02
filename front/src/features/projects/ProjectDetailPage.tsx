import { useEffect } from "react"
import { Link, useParams } from "react-router-dom"
import { ArrowLeft, Database } from "lucide-react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { ProductionProgressPanel } from "@/features/dashboard/ProductionProgressPanel"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import { cn } from "@/lib/utils"

export function ProjectDetailPage() {
  const { projectId: paramId = "" } = useParams()
  const projects = useProjects()
  const currentProjectId = useWorkspaceStore((s) => s.projectId)
  const currentDatasetId = useWorkspaceStore((s) => s.datasetId)
  const selectProject = useWorkspaceStore((s) => s.selectProject)
  const selectDataset = useWorkspaceStore((s) => s.selectDataset)
  const project = projects.data?.find((p) => p.id === paramId)
  const datasets = useDatasets(paramId)
  const datasetId =
    datasets.data?.some((d) => d.id === currentDatasetId) &&
    currentProjectId === paramId
      ? currentDatasetId
      : ""

  useEffect(() => {
    if (paramId && currentProjectId !== paramId) selectProject(paramId)
  }, [paramId, currentProjectId, selectProject])

  if (projects.isPending) return <LoadingState label="读取项目" />
  if (projects.isError)
    return (
      <WorkspaceLayout title="项目" description="">
        <ErrorState
          error={projects.error}
          onRetry={() => void projects.refetch()}
        />
      </WorkspaceLayout>
    )
  if (!project) {
    return (
      <WorkspaceLayout title="项目" description="">
        <EmptyState title="项目不存在" />
        <Button asChild variant="outline" className="mt-3">
          <Link to="/">返回工作台</Link>
        </Button>
      </WorkspaceLayout>
    )
  }

  return (
    <WorkspaceLayout
      title={project.name}
      description={`编码 ${project.code} · 状态 ${project.status}`}
      actions={
        <div className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <Link to="/">
              <ArrowLeft size={14} className="mr-1" />
              工作台
            </Link>
          </Button>
          <Button asChild size="sm">
            <Link to="/datasets">管理数据集</Link>
          </Button>
        </div>
      }
    >
      <div className="space-y-5">
        <section className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="font-semibold">数据集</h2>
            {datasets.isFetching && (
              <span className="text-xs text-muted-foreground">刷新中…</span>
            )}
          </div>
          {datasets.isError ? (
            <ErrorState
              error={datasets.error}
              onRetry={() => void datasets.refetch()}
            />
          ) : datasets.isPending ? (
            <LoadingState label="读取数据集" />
          ) : !datasets.data?.length ? (
            <EmptyState title="该项目暂无数据集" />
          ) : (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {datasets.data.map((d) => {
                const active = datasetId === d.id
                return (
                  <button
                    key={d.id}
                    type="button"
                    onClick={() => selectDataset(paramId, d.id)}
                    className="text-left"
                  >
                    <Card
                      className={cn(
                        "h-full transition-colors hover:bg-muted/30",
                        active && "ring-1 ring-foreground/30",
                      )}
                    >
                      <CardHeader>
                        <div className="flex items-start gap-2">
                          <Database
                            size={16}
                            className="mt-1 shrink-0 text-muted-foreground"
                          />
                          <div className="min-w-0">
                            <CardTitle className="truncate text-sm">
                              {d.name}
                            </CardTitle>
                            <CardDescription>
                              {d.field_count} 字段
                              {active ? " · 已选中" : ""}
                            </CardDescription>
                          </div>
                        </div>
                      </CardHeader>
                      <CardContent className="text-xs text-muted-foreground">
                        点击选择后查看生产进度
                      </CardContent>
                    </Card>
                  </button>
                )
              })}
            </div>
          )}
        </section>

        {datasetId ? (
          <ProductionProgressPanel
            projectId={paramId}
            datasetId={datasetId}
          />
        ) : (
          <p className="text-sm text-muted-foreground">
            选择一个数据集，查看审核进度与生产阶段。
          </p>
        )}
      </div>
    </WorkspaceLayout>
  )
}

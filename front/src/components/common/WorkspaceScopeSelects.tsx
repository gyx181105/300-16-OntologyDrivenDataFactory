import { useMemo } from "react"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import type { Dataset, Project } from "@/types/api"

export type WorkspaceScopeSelectsProps = {
  /** 治理执行中等场景禁用切换 */
  disabled?: boolean
  className?: string
  size?: "sm" | "md"
  /** 选中数据集后显示「数据条数 / 字段数」，默认开启 */
  showStats?: boolean
  /** 作用域变化回调（写入 store 之后） */
  onScopeChange?: (scope: {
    projectId: string
    datasetId: string
    project: Project | null
    dataset: Dataset | null
  }) => void
}

function formatCount(n: number) {
  return new Intl.NumberFormat("zh-CN").format(n)
}

/**
 * 公用工作区作用域选择器：项目 / 数据集。
 *
 * - 写入 `useWorkspaceStore`，与 `DatasetSelector`、生产阶段条共用同一作用域
 * - 数据集选中后展示 `row_count`（数据条数）与 `field_count`（字段数）
 *
 * @example
 * ```tsx
 * <WorkspaceLayout toolbar={<WorkspaceScopeSelects />}>
 *   <DatasetSelector>{(p, d) => <Panel projectId={p} datasetId={d} />}</DatasetSelector>
 * </WorkspaceLayout>
 * ```
 */
export function WorkspaceScopeSelects({
  disabled = false,
  className = "",
  size = "md",
  showStats = true,
  onScopeChange,
}: WorkspaceScopeSelectsProps) {
  const projects = useProjects()
  const selectProject = useWorkspaceStore((s) => s.selectProject)
  const selectDataset = useWorkspaceStore((s) => s.selectDataset)
  const storedProject = useWorkspaceStore((s) => s.projectId)
  const storedDataset = useWorkspaceStore((s) => s.datasetId)

  const projectId = projects.data?.some((p) => p.id === storedProject)
    ? storedProject
    : ""
  const datasets = useDatasets(projectId)
  const datasetId = datasets.data?.some((d) => d.id === storedDataset)
    ? storedDataset
    : ""

  const project = useMemo(
    () => projects.data?.find((p) => p.id === projectId) ?? null,
    [projects.data, projectId],
  )
  const dataset = useMemo(
    () => datasets.data?.find((d) => d.id === datasetId) ?? null,
    [datasets.data, datasetId],
  )

  const box =
    size === "sm"
      ? "rounded border bg-background px-2 py-1 text-xs"
      : "rounded border bg-background px-3 py-2 text-sm"
  const statsClass =
    size === "sm"
      ? "text-xs text-muted-foreground"
      : "text-sm text-muted-foreground"

  const emit = (nextProjectId: string, nextDatasetId: string) => {
    if (!onScopeChange) return
    const nextProject =
      projects.data?.find((p) => p.id === nextProjectId) ?? null
    const nextDataset =
      nextProjectId === projectId
        ? (datasets.data?.find((d) => d.id === nextDatasetId) ?? null)
        : null
    onScopeChange({
      projectId: nextProjectId,
      datasetId: nextDatasetId,
      project: nextProject,
      dataset: nextDataset,
    })
  }

  return (
    <div
      className={"flex flex-wrap items-center gap-2 " + className}
      role="group"
      aria-label="工作项目与数据集"
    >
      <select
        aria-label="项目"
        className={"min-w-[8rem] max-w-[18rem] truncate " + box}
        value={projectId}
        disabled={disabled || projects.isPending || !projects.data?.length}
        onChange={(e) => {
          const id = e.target.value
          if (!id) return
          selectProject(id)
          emit(id, "")
        }}
      >
        <option value="" disabled>
          选择项目…
        </option>
        {(projects.data ?? []).map((p) => (
          <option key={p.id} value={p.id}>
            {p.name}
          </option>
        ))}
      </select>

      <span className="text-muted-foreground" aria-hidden>
        /
      </span>

      <select
        aria-label="数据集"
        className={"min-w-[8rem] max-w-[18rem] truncate " + box}
        value={datasetId}
        disabled={
          disabled || !projectId || datasets.isPending || !datasets.data?.length
        }
        onChange={(e) => {
          const id = e.target.value
          if (!id || !projectId) return
          selectDataset(projectId, id)
          emit(projectId, id)
        }}
      >
        <option value="" disabled>
          {projectId
            ? datasets.data?.length
              ? "选择数据集…"
              : "暂无数据集"
            : "先选项目"}
        </option>
        {(datasets.data ?? []).map((d) => (
          <option key={d.id} value={d.id}>
            {d.name}
          </option>
        ))}
      </select>

      {showStats && dataset && (
        <div
          className={"flex flex-wrap items-center gap-x-3 gap-y-1 " + statsClass}
          aria-live="polite"
        >
          <span>
            数据条数{" "}
            <span className="font-mono tabular-nums text-foreground">
              {formatCount(dataset.row_count)}
            </span>
          </span>
          <span className="text-border" aria-hidden>
            ·
          </span>
          <span>
            字段数{" "}
            <span className="font-mono tabular-nums text-foreground">
              {formatCount(dataset.field_count)}
            </span>
          </span>
        </div>
      )}
    </div>
  )
}

/** 别名：其它页面可按语义名引用同一组件。 */
export const ProjectDatasetScope = WorkspaceScopeSelects

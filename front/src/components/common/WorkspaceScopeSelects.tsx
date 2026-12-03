import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"

type Props = {
  /** 治理执行中等场景禁用切换 */
  disabled?: boolean
  className?: string
  size?: "sm" | "md"
}

/** 当前工作项目 / 数据集下拉，写入 workspace store。 */
export function WorkspaceScopeSelects({
  disabled = false,
  className = "",
  size = "md",
}: Props) {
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

  const box =
    size === "sm"
      ? "rounded border bg-background px-2 py-1 text-xs"
      : "rounded border bg-background px-3 py-2 text-sm"

  return (
    <div className={"flex flex-wrap items-center gap-2 " + className}>
      <select
        aria-label="工作项目"
        className={"min-w-[8rem] max-w-[14rem] " + box}
        value={projectId}
        disabled={disabled || projects.isPending || !projects.data?.length}
        onChange={(e) => {
          const id = e.target.value
          if (!id) return
          selectProject(id)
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
        aria-label="工作数据集"
        className={"min-w-[8rem] max-w-[16rem] " + box}
        value={datasetId}
        disabled={
          disabled || !projectId || datasets.isPending || !datasets.data?.length
        }
        onChange={(e) => {
          const id = e.target.value
          if (!id || !projectId) return
          selectDataset(projectId, id)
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
    </div>
  )
}

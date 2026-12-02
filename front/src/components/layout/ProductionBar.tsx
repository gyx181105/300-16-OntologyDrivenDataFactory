import { Link, useLocation } from "react-router-dom"
import { ArrowRight, Database, FolderKanban } from "lucide-react"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useProductionProgress } from "@/hooks/use-production-progress"
import { useWorkspaceStore } from "@/stores/workspace-store"
import {
  linkStateForStep,
  stepTones,
} from "@/features/dashboard/production-journey"

export const productionSteps = [
  { path: "/datasets", title: "导入数据", hint: "上传 CSV 或选择已有数据集" },
  { path: "/profiling", title: "数据画像", hint: "检查字段类型、缺失值与分布" },
  {
    path: "/cognitive-v2",
    title: "识别与审核",
    hint: "整表生成本体草案，审核字段映射与规则",
  },
  {
    path: "/gir-v2",
    title: "治理生产",
    hint: "规则包驱动治理计划并执行",
  },
  { path: "/exports", title: "数据资产", hint: "登记治理产物，下载并回看来源" },
  {
    path: "/learning-factory",
    title: "持续学习",
    hint: "重新构建样本，检查知识回流并导出",
  },
]

function stepIndex(pathname: string) {
  const exact = productionSteps.findIndex((s) => s.path === pathname)
  if (exact >= 0) return exact
  // 质量/血缘弱关联到治理步，步骤条仍可用
  if (pathname === "/quality" || pathname === "/lineage") return 3
  return -1
}

export function ProductionBar() {
  const projects = useProjects()
  const store = useWorkspaceStore()
  const projectId = projects.data?.some((p) => p.id === store.projectId)
    ? store.projectId
    : ""
  const datasets = useDatasets(projectId)
  const datasetId = datasets.data?.some((d) => d.id === store.datasetId)
    ? store.datasetId
    : ""
  const progress = useProductionProgress(projectId, datasetId)
  const { pathname } = useLocation()
  const step = stepIndex(pathname)
  const current = step >= 0 ? productionSteps[step] : null
  const next = step >= 0 ? productionSteps[step + 1] : null
  const tones = stepTones(productionSteps, progress.data, !!datasetId)
  const job = progress.data?.latest_job
  const showQuality = job?.status === "validated"

  return (
    <div className="shrink-0 border-b bg-background">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-2 text-sm">
        <span className="text-xs font-medium text-muted-foreground">
          工作空间
        </span>
        <label className="flex min-w-0 items-center gap-2">
          <FolderKanban size={15} aria-hidden />
          <select
            aria-label="全局项目"
            className="max-w-52 rounded-md border bg-background px-2 py-1.5"
            value={projectId}
            onChange={(e) => store.selectProject(e.target.value)}
          >
            <option value="">选择项目</option>
            {projects.data?.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </label>
        <label className="flex min-w-0 items-center gap-2">
          <Database size={15} aria-hidden />
          <select
            aria-label="全局数据集"
            className="max-w-60 rounded-md border bg-background px-2 py-1.5"
            disabled={!projectId}
            value={datasetId}
            onChange={(e) => store.selectDataset(projectId, e.target.value)}
          >
            <option value="">选择数据集</option>
            {datasets.data?.map((d) => (
              <option key={d.id} value={d.id}>
                {d.name}
              </option>
            ))}
          </select>
        </label>

        {(projects.isError || datasets.isError) && (
          <button
            type="button"
            className="text-xs text-destructive underline"
            onClick={() => {
              void projects.refetch()
              if (projectId) void datasets.refetch()
            }}
          >
            加载失败，重试
          </button>
        )}

        {step >= 0 && (
          <>
            <div
              className="mx-1 hidden h-4 w-px bg-border sm:block"
              aria-hidden
            />
            <nav
              aria-label="数据生产阶段"
              className="flex min-w-0 flex-1 flex-wrap items-center gap-1"
            >
              {productionSteps.map((s, i) => {
                const tone = tones[i] ?? "todo"
                const active = step === i
                return (
                  <Link
                    key={s.path}
                    to={s.path}
                    state={linkStateForStep(s.path, progress.data)}
                    title={
                      s.hint +
                      (tone === "done"
                        ? " · 已完成"
                        : tone === "current"
                          ? " · 进行中"
                          : "")
                    }
                    aria-current={active ? "step" : undefined}
                    className={
                      "rounded-md px-2 py-1 text-xs " +
                      (active
                        ? "bg-foreground font-medium text-background"
                        : tone === "done"
                          ? "text-emerald-600 hover:bg-muted"
                          : "text-muted-foreground hover:bg-muted")
                    }
                  >
                    {tone === "done" ? "✓ " : ""}
                    {String(i + 1).padStart(2, "0")} {s.title}
                  </Link>
                )
              })}
            </nav>
            {current && (
              <p
                className="hidden max-w-xs truncate text-xs text-muted-foreground lg:block"
                title={current.hint}
              >
                {current.hint}
              </p>
            )}
            {showQuality && (
              <Link
                className="text-xs font-medium underline underline-offset-4"
                to="/quality"
                state={{ jobId: job!.id }}
              >
                质量
              </Link>
            )}
            {next && (
              <Link
                className="inline-flex items-center gap-1 text-xs font-medium underline underline-offset-4"
                to={next.path}
                state={linkStateForStep(next.path, progress.data)}
              >
                下一阶段 <ArrowRight size={13} aria-hidden />
              </Link>
            )}
          </>
        )}

        {step < 0 && (
          <Link
            to="/"
            className="ml-auto text-xs text-muted-foreground underline underline-offset-4"
          >
            工作台
          </Link>
        )}
      </div>
    </div>
  )
}

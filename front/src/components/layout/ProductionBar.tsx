import { Link, useLocation } from "react-router-dom"
import { ArrowRight } from "lucide-react"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useProductionProgress } from "@/hooks/use-production-progress"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { WorkspaceScopeSelects } from "@/components/common/WorkspaceScopeSelects"
import {
  linkStateForStep,
  productionSteps,
  stepTones,
} from "@/features/dashboard/production-journey"

function stepIndex(pathname: string) {
  const exact = productionSteps.findIndex((s) => s.path === pathname)
  if (exact >= 0) return exact
  if (pathname === "/quality" || pathname === "/lineage") return 3
  return -1
}

/** 仅在生产阶段页显示步骤条；可直接切换当前项目 / 数据集。 */
export function ProductionBar() {
  const { pathname } = useLocation()
  const step = stepIndex(pathname)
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

  if (step < 0) return null

  const current = productionSteps[step]
  const next = productionSteps[step + 1]
  const tones = stepTones(productionSteps, progress.data, !!datasetId)
  const job = progress.data?.latest_job
  const showQuality = job?.status === "validated"

  return (
    <div className="shrink-0 border-b bg-background">
      <div className="flex flex-wrap items-center gap-x-3 gap-y-2 px-5 py-2 text-sm">
        <WorkspaceScopeSelects size="sm" />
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
      </div>
    </div>
  )
}

/** @deprecated 请从 production-journey 导入 */
export { productionSteps }

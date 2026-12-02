import { Link } from "react-router-dom"
import { ArrowRight } from "lucide-react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { productionSteps } from "@/components/layout/ProductionBar"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { useProductionProgress } from "@/hooks/use-production-progress"
import { useSystemInfo } from "@/hooks/use-system"
import { useProjects } from "@/hooks/use-projects"
import { Button } from "@/components/ui/button"
import {
  JOB_STATUS_LABEL,
  journeyGap,
  journeyNext,
  linkStateForStep,
  stepTones,
} from "./production-journey"

function toneClass(tone: "todo" | "current" | "done") {
  if (tone === "done") return "border-emerald-700/40 bg-emerald-950/20"
  if (tone === "current") return "border-foreground/40 bg-muted/40"
  return "hover:bg-muted/40"
}

function Progress({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
}) {
  const q = useProductionProgress(projectId, datasetId)
  const p = q.data
  if (q.isError)
    return (
      <section className="rounded-lg border p-4">
        <p role="alert" className="text-sm text-destructive">
          {q.error.message}
        </p>
        <Button variant="outline" onClick={() => void q.refetch()}>
          重试
        </Button>
      </section>
    )
  if (!p)
    return (
      <p className="text-sm text-muted-foreground">
        正在读取已保存的业务进度…
      </p>
    )

  const count = Object.keys(p.reviewed).length
  const job = p.latest_job
  const next = journeyNext(p)
  const gap = journeyGap(p)
  const tones = stepTones(productionSteps, p, true)

  return (
    <div className="space-y-5">
      <section className="space-y-4 rounded-lg border p-5">
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-semibold">继续上次工作</h2>
          <Button
            variant="outline"
            onClick={() => void q.refetch()}
            disabled={q.isFetching}
          >
            刷新进度
          </Button>
        </div>

        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          {[
            ["字段总数", p.total_fields],
            ["已审核", count],
            ["已映射", p.mapped],
            ["已注册资产", p.asset_count],
          ].map(([k, v]) => (
            <div key={String(k)} className="rounded-md border p-3">
              <p className="text-xs text-muted-foreground">{k}</p>
              <p className="text-2xl font-semibold tabular-nums">{v}</p>
            </div>
          ))}
        </div>

        <div className="h-2 overflow-hidden rounded bg-muted">
          <div
            className="h-full bg-emerald-700"
            style={{
              width: (count / Math.max(1, p.total_fields)) * 100 + "%",
            }}
          />
        </div>

        <p className="text-sm">{gap}</p>
        <p className="text-xs text-muted-foreground">
          最近治理任务：
          {job ? (JOB_STATUS_LABEL[job.status] ?? job.status) : "尚未创建"}
          {job?.status === "validated" ? ` · ${job.id.slice(0, 8)}…` : ""}
        </p>

        <div className="flex flex-wrap items-center gap-2">
          <Link
            className="inline-flex items-center gap-2 rounded-md bg-foreground px-4 py-2 text-sm text-background"
            to={next.path}
            state={next.state}
          >
            {next.title}
            <ArrowRight size={15} />
          </Link>
          {job?.status === "validated" && (
            <>
              <Button asChild variant="outline" size="sm">
                <Link to="/quality" state={{ jobId: job.id }}>
                  查看质量
                </Link>
              </Button>
              <Button asChild variant="outline" size="sm">
                <Link to="/gir-v2" state={{ jobId: job.id }}>
                  治理结果
                </Link>
              </Button>
            </>
          )}
        </div>
      </section>

      <div className="grid gap-3 md:grid-cols-2">
        {productionSteps.map((s, i) => {
          const tone = tones[i] ?? "todo"
          const state = linkStateForStep(s.path, p)
          return (
            <Link
              key={s.path}
              to={s.path}
              state={state}
              className={
                "group rounded-lg border p-5 transition-colors " +
                toneClass(tone)
              }
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs text-muted-foreground">
                  STEP {String(i + 1).padStart(2, "0")}
                </span>
                <span className="text-xs text-muted-foreground">
                  {tone === "done"
                    ? "已完成"
                    : tone === "current"
                      ? "进行中"
                      : "待开始"}
                </span>
              </div>
              <h3 className="mt-3 text-lg font-medium">{s.title}</h3>
              <p className="mt-2 text-sm text-muted-foreground">{s.hint}</p>
              <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium underline underline-offset-4">
                进入{s.title}
                <ArrowRight size={14} className="opacity-60" />
              </span>
            </Link>
          )
        })}
      </div>
    </div>
  )
}

function SystemStrip() {
  const system = useSystemInfo()
  const projects = useProjects()
  if (system.isPending && projects.isPending) return null
  const version = system.data?.application.version
  const ready = system.data?.status.ready
  const env = system.data?.application.environment
  const count = projects.data?.length
  return (
    <p className="text-xs text-muted-foreground">
      {[
        count != null ? `项目 ${count}` : null,
        version ? `v${version}` : null,
        env ?? null,
        ready != null ? (ready ? "就绪" : "未就绪") : null,
      ]
        .filter(Boolean)
        .join(" · ")}
      <span className="mx-2">·</span>
      <Link className="underline underline-offset-4" to="/projects">
        项目管理
      </Link>
    </p>
  )
}

export function DashboardPage() {
  return (
    <WorkspaceLayout
      title="工作台"
      description="选择顶部工作空间，按业务阶段完成数据生产与知识回流。"
    >
      <div className="space-y-5">
        <section className="space-y-3 rounded-lg border p-5">
          <p className="text-xs tracking-widest text-muted-foreground">
            COGNITIVE DATA FACTORY
          </p>
          <h2 className="text-2xl font-semibold tracking-tight">
            从原始数据到可信资产
          </h2>
          <SystemStrip />
        </section>
        <DatasetSelector>
          {(projectId, datasetId) => (
            <Progress projectId={projectId} datasetId={datasetId} />
          )}
        </DatasetSelector>
      </div>
    </WorkspaceLayout>
  )
}

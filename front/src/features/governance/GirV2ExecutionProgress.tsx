import { useMemo } from "react"
import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"

type Step = {
  node_id: string
  depends_on: string[]
  operator: { kind: string; field_id: string }
}

const OP_LABEL: Record<string, string> = {
  NORMALIZE: "去空格",
  CAST: "类型转换",
  VALIDATE: "必填校验",
  MASK: "遮盖",
}

const OP_DETAIL: Record<string, string> = {
  NORMALIZE: "去掉字段值首尾空白",
  CAST: "按目标类型转换字段值",
  VALIDATE: "检查空值 / 空白，不合格行隔离",
  MASK: "对合格产物做脱敏遮盖",
}

function opLabel(kind: string) {
  return OP_LABEL[kind.toUpperCase()] ?? kind
}

function opDetail(kind: string) {
  return OP_DETAIL[kind.toUpperCase()] ?? "执行治理处理"
}

export type RunPhase = "idle" | "prepare" | "compile" | "execute" | "done" | "error"

const PHASES = [
  { id: "prepare", label: "准备映射" },
  { id: "compile", label: "编译计划" },
  { id: "execute", label: "执行治理" },
  { id: "done", label: "完成" },
] as const

/** 运行中的阶段进度 */
export function GirV2RunPhases({ phase }: { phase: RunPhase }) {
  const idx =
    phase === "prepare"
      ? 0
      : phase === "compile"
        ? 1
        : phase === "execute"
          ? 2
          : phase === "done"
            ? 3
            : phase === "error"
              ? 2
              : -1
  const pct = idx < 0 ? 0 : Math.round(((idx + (phase === "done" ? 1 : 0.45)) / 4) * 100)

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>执行进度</span>
        <span className="tabular-nums">{Math.min(100, pct)}%</span>
      </div>
      <div className="h-2 overflow-hidden rounded-full bg-muted">
        <div
          className={
            "h-full transition-all duration-500 " +
            (phase === "error" ? "bg-destructive" : "bg-foreground/80")
          }
          style={{ width: `${Math.min(100, pct)}%` }}
        />
      </div>
      <ol className="grid grid-cols-4 gap-1 text-center text-xs">
        {PHASES.map((p, i) => {
          const done = phase === "done" || idx > i
          const active = phase !== "done" && phase !== "idle" && idx === i
          const failed = phase === "error" && idx === i
          return (
            <li
              key={p.id}
              className={
                failed
                  ? "font-medium text-destructive"
                  : done
                    ? "text-foreground"
                    : active
                      ? "font-medium text-foreground"
                      : "text-muted-foreground"
              }
            >
              {done ? "✓ " : active ? "… " : ""}
              {p.label}
            </li>
          )
        })}
      </ol>
    </div>
  )
}

/** 完成后的执行过程：按字段展示每一步 */
export function GirV2ExecutionProgress({
  steps,
  columns,
  failByNode,
}: {
  steps: Step[]
  columns: Record<string, string>
  failByNode?: Map<string, number>
}) {
  const fails = failByNode ?? new Map<string, number>()

  const groups = useMemo(() => {
    const map = new Map<
      string,
      { fieldId: string; fieldName: string; steps: Step[] }
    >()
    for (const s of steps) {
      const fieldId = s.operator.field_id
      const existing = map.get(fieldId)
      if (existing) existing.steps.push(s)
      else {
        map.set(fieldId, {
          fieldId,
          fieldName: columns[fieldId] ?? fieldId,
          steps: [s],
        })
      }
    }
    return [...map.values()]
  }, [steps, columns])

  const total = steps.length
  const failedSteps = steps.filter((s) => (fails.get(s.node_id) ?? 0) > 0).length
  const okSteps = total - failedSteps

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
        <span className="font-medium">执行过程</span>
        <span className="text-xs text-muted-foreground">
          {okSteps}/{total} 步完成
          {failedSteps > 0 ? ` · ${failedSteps} 步有隔离` : ""}
        </span>
      </div>

      <ul className="space-y-3">
        {groups.map((g, gi) => {
          const fieldFails = g.steps.reduce(
            (n, s) => n + (fails.get(s.node_id) ?? 0),
            0,
          )
          return (
            <li key={g.fieldId} className="rounded-md border p-3">
              <div className="mb-2 flex flex-wrap items-baseline justify-between gap-2">
                <div>
                  <span className="text-xs text-muted-foreground">
                    字段 {gi + 1}/{groups.length}
                  </span>
                  <div className="font-medium">{g.fieldName}</div>
                </div>
                <span className="text-xs text-muted-foreground">
                  {fieldFails > 0 ? `隔离累计 ${fieldFails} 行次` : "全部通过"}
                </span>
              </div>
              <ol className="space-y-2">
                {g.steps.map((s, si) => {
                  const failed = fails.get(s.node_id) ?? 0
                  return (
                    <li key={s.node_id} className="flex gap-3 text-sm">
                      <span
                        className={
                          "mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[11px] " +
                          (failed > 0
                            ? "border-destructive/50 text-destructive"
                            : "border-foreground/30")
                        }
                        aria-hidden
                      >
                        {failed > 0 ? "!" : "✓"}
                      </span>
                      <div className="min-w-0 flex-1">
                        <div className="flex flex-wrap items-baseline gap-x-2">
                          <span className="text-xs text-muted-foreground">
                            第 {si + 1} 步
                          </span>
                          <span className="font-medium">
                            {opLabel(s.operator.kind)}
                          </span>
                        </div>
                        <p className="text-xs text-muted-foreground">
                          {opDetail(s.operator.kind)}
                          {failed > 0
                            ? ` · 本步隔离 ${failed} 行`
                            : " · 已完成"}
                        </p>
                      </div>
                    </li>
                  )
                })}
              </ol>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/** 拉取结果失败统计后渲染执行过程 */
export function GirV2ExecutionProgressPanel({
  base,
  jobId,
  steps,
  columns,
}: {
  base: string
  jobId: string
  steps: Step[]
  columns: Record<string, string>
}) {
  const q = useQuery({
    queryKey: ["gir-v2-result", base, jobId],
    queryFn: async () =>
      (
        await apiClient.get<{
          quality: {
            rules: { node_id: string; failed_rows: number }[]
          }
        }>(base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/result")
      ).data,
  })

  const failByNode = useMemo(() => {
    const m = new Map<string, number>()
    for (const r of q.data?.quality.rules ?? []) {
      m.set(r.node_id, r.failed_rows)
    }
    return m
  }, [q.data])

  return (
    <section className="space-y-3 rounded-md border p-4">
      <GirV2ExecutionProgress
        steps={steps}
        columns={columns}
        failByNode={failByNode}
      />
    </section>
  )
}

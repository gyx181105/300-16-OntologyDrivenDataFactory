import { useEffect, useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { ErrorState } from "@/components/common/ErrorState"
import type { RunPhase } from "./GirV2ExecutionProgress"

type Report = {
  quality: {
    total_rows: number
    passed_rows: number
    rejected_rows: number
    pass_ratio: number | null
    rules: {
      node_id: string
      failed_rows: number
      failure_ratio: number | null
    }[]
  }
  lineage: {
    ontology_id: string
    ontology_version: string
    policy_version: string
    output_hash: string
    fields: {
      field_id: string
      physical_name: string
      input_type: string
      output_type: string
    }[]
    nodes: {
      node_id: string
      field_id: string
      concept_id: string
      operator: string
      review_id: string
      failed_count: number
    }[]
  }
}

function phaseProgress(phase: RunPhase, pending: boolean): number {
  if (phase === "done" && !pending) return 1
  if (phase === "idle") return 0
  if (phase === "error") return 0.55
  if (phase === "prepare") return pending ? 0.18 : 0.25
  if (phase === "compile") return pending ? 0.42 : 0.5
  if (phase === "execute") return pending ? 0.72 : 0.85
  return 0
}

function easeOut(t: number) {
  const x = Math.min(1, Math.max(0, t))
  return 1 - (1 - x) * (1 - x)
}

/** 随 progress(0~1) 从 0 过渡到 target */
function useProgressValue(target: number, progress: number) {
  return Math.round(target * easeOut(progress))
}

/**
 * 治理结果指标：放在执行进度下方，数字随进度变化。
 * - 运行中：按阶段进度预览增长
 * - 完成后：用真实结果并播一段补间
 */
export function GirV2ResultMetrics({
  base,
  jobId,
  phase,
  pending,
}: {
  base: string
  jobId?: string
  phase: RunPhase
  pending: boolean
}) {
  const q = useQuery({
    queryKey: ["gir-v2-result", base, jobId],
    enabled: !!jobId,
    queryFn: async () =>
      (
        await apiClient.get<Report>(
          base + "/gir-v2/jobs/" + encodeURIComponent(jobId!) + "/result",
        )
      ).data,
  })

  const [play, setPlay] = useState(0)
  useEffect(() => {
    if (!q.data || pending) {
      setPlay(0)
      return
    }
    setPlay(0)
    const start = performance.now()
    const dur = 900
    let raf = 0
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / dur)
      setPlay(t)
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
    return () => cancelAnimationFrame(raf)
  }, [q.data, jobId, pending])

  const stage = phaseProgress(phase, pending)
  // 运行中：数字随阶段进度爬升；完成后：从 0 补间到真实值
  const progress = pending || !q.data ? stage : play

  const quality = q.data?.quality
  const total = useProgressValue(quality?.total_rows ?? 0, progress)
  const passed = useProgressValue(quality?.passed_rows ?? 0, progress)
  const rejected = useProgressValue(quality?.rejected_rows ?? 0, progress)
  const passPct =
    quality?.pass_ratio == null
      ? null
      : Number((quality.pass_ratio * 100 * easeOut(progress)).toFixed(2))

  if (phase === "idle" && !jobId) return null
  if (q.isError && jobId)
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />

  return (
    <div className="space-y-3 border-t pt-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium">治理结果</h2>
        {!q.data && pending && (
          <span className="text-xs text-muted-foreground">统计生成中…</span>
        )}
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {(
          [
            ["原始记录", total],
            ["合格记录", passed],
            ["隔离记录", rejected],
            [
              "通过率",
              passPct === null
                ? pending
                  ? "…"
                  : "—"
                : passPct.toFixed(2) + "%",
            ],
          ] as const
        ).map(([label, value]) => (
          <div key={label} className="rounded-md border p-3">
            <p className="text-xs text-muted-foreground">{label}</p>
            <p className="text-2xl tabular-nums">{value}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

/** 完整结果（含血缘），保留给需要详情的场景 */
export function GirV2Result({
  base,
  jobId,
  compact = false,
}: {
  base: string
  jobId: string
  compact?: boolean
}) {
  const q = useQuery({
    queryKey: ["gir-v2-result", base, jobId],
    queryFn: async () =>
      (
        await apiClient.get<Report>(
          base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/result",
        )
      ).data,
  })
  if (q.isError)
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data)
    return <p className="text-sm text-muted-foreground">加载治理结果…</p>
  if (compact) return null

  const { quality, lineage } = q.data
  return (
    <section className="space-y-4 rounded-md border p-4">
      <h3 className="text-sm font-medium">算子失败统计</h3>
      {quality.rules.map((r) => (
        <div
          key={r.node_id}
          className="grid grid-cols-[80px_1fr_60px] items-center gap-3 text-xs"
        >
          <span>{r.node_id}</span>
          <div className="h-2 rounded bg-muted">
            <div
              className="h-full rounded bg-amber-500"
              style={{ width: (r.failure_ratio ?? 0) * 100 + "%" }}
            />
          </div>
          <span className="text-right tabular-nums">{r.failed_rows}</span>
        </div>
      ))}
      <h3 className="text-sm font-medium">字段与算子血缘</h3>
      <p className="text-xs text-muted-foreground">
        {lineage.ontology_id} / {lineage.ontology_version} · 策略{" "}
        {lineage.policy_version}
      </p>
      <div className="max-h-96 overflow-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr>
              {["字段", "类型转换", "概念", "算子", "审核来源"].map((t) => (
                <th key={t} className="p-2">
                  {t}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {lineage.nodes.map((n) => {
              const f = lineage.fields.find((x) => x.field_id === n.field_id)
              return (
                <tr key={n.node_id} className="border-t">
                  <td className="p-2">{f?.physical_name ?? n.field_id}</td>
                  <td className="p-2">
                    {f?.input_type} → {f?.output_type}
                  </td>
                  <td className="p-2">{n.concept_id}</td>
                  <td className="p-2">{n.operator}</td>
                  <td className="break-all p-2">{n.review_id}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
    </section>
  )
}

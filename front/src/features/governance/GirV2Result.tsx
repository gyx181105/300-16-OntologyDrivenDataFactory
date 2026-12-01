import { useEffect, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { ErrorState } from "@/components/common/ErrorState"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { downloadArtifact } from "./downloadArtifact"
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

type PreviewKind = "input" | "processed" | "quarantine"

type RowsPreview = {
  kind: PreviewKind
  label: string
  columns: string[]
  rows: Record<string, string | number | boolean | null>[]
  offset: number
  total: number
  masked: boolean
}

const PREVIEW_PAGE = 20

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

function formatCell(value: string | number | boolean | null) {
  if (value === null) return "∅"
  if (typeof value === "boolean") return value ? "true" : "false"
  return String(value)
}

function GirRowsPreviewDialog({
  open,
  onOpenChange,
  base,
  jobId,
  kind,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  base: string
  jobId: string
  kind: PreviewKind | null
}) {
  const [offset, setOffset] = useState(0)

  useEffect(() => {
    if (open) setOffset(0)
  }, [open, kind, jobId])

  const q = useQuery({
    queryKey: ["gir-v2-rows-preview", base, jobId, kind, offset],
    enabled: open && !!kind && !!jobId,
    queryFn: async () =>
      (
        await apiClient.get<RowsPreview>(
          base +
            "/gir-v2/jobs/" +
            encodeURIComponent(jobId) +
            "/rows-preview",
          {
            params: {
              kind: kind!,
              offset,
              limit: PREVIEW_PAGE,
            },
          },
        )
      ).data,
  })

  const download = useMutation({
    mutationFn: async () => {
      if (!kind) throw new Error("未选择预览类型")
      const names: Record<PreviewKind, string> = {
        input: "input",
        processed: "processed",
        quarantine: "quarantine",
      }
      await downloadArtifact(
        base +
          "/gir-v2/jobs/" +
          encodeURIComponent(jobId) +
          "/download?kind=" +
          encodeURIComponent(kind),
        `${names[kind]}-${jobId.slice(0, 8)}.csv`,
      )
    },
  })

  const total = q.data?.total ?? 0
  const end = Math.min(total, offset + (q.data?.rows.length ?? 0))
  const canPrev = offset > 0
  const canNext = end < total

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[85vh] w-[min(96vw,72rem)] max-w-none flex-col gap-3 sm:max-w-none">
        <DialogHeader>
          <div className="flex flex-wrap items-start justify-between gap-3 pr-8">
            <div className="space-y-1.5">
              <DialogTitle>{q.data?.label ?? "数据预览"}</DialogTitle>
              <DialogDescription>
                {kind === "input"
                  ? "治理输入快照样本"
                  : kind === "processed"
                    ? "合格产物样本"
                    : "隔离产物样本"}
                {q.data
                  ? ` · 共 ${q.data.total.toLocaleString("zh-CN")} 行`
                  : ""}
              </DialogDescription>
            </div>
            <Button
              variant="outline"
              size="sm"
              disabled={!kind || download.isPending}
              onClick={() => download.mutate()}
            >
              {download.isPending ? "下载中…" : "下载 CSV"}
            </Button>
          </div>
        </DialogHeader>

        {q.isError && (
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        )}
        {download.isError && (
          <p role="alert" className="text-sm text-destructive">
            {download.error.message}
          </p>
        )}
        {q.isPending && (
          <p className="text-sm text-muted-foreground">加载预览…</p>
        )}
        {q.data && (
          <>
            <div className="min-h-0 flex-1 overflow-auto rounded border">
              {q.data.rows.length === 0 ? (
                <p className="p-4 text-sm text-muted-foreground">暂无记录</p>
              ) : (
                <table className="w-max min-w-full text-left text-xs">
                  <thead className="sticky top-0 bg-background">
                    <tr>
                      <th className="border-b px-2 py-1.5 text-muted-foreground">
                        #
                      </th>
                      {q.data.columns.map((col) => (
                        <th
                          key={col}
                          className="border-b px-2 py-1.5 font-medium whitespace-nowrap"
                        >
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {q.data.rows.map((row, i) => (
                      <tr key={offset + i} className="border-t">
                        <td className="px-2 py-1.5 tabular-nums text-muted-foreground">
                          {offset + i + 1}
                        </td>
                        {q.data.columns.map((col) => (
                          <td
                            key={col}
                            className="max-w-[14rem] truncate px-2 py-1.5 whitespace-nowrap"
                            title={formatCell(row[col] ?? null)}
                          >
                            {formatCell(row[col] ?? null)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-muted-foreground">
                {total === 0
                  ? "0 行"
                  : `第 ${offset + 1}–${end} 行 / ${total.toLocaleString("zh-CN")}`}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!canPrev || q.isFetching}
                  onClick={() => setOffset((o) => Math.max(0, o - PREVIEW_PAGE))}
                >
                  上一页
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!canNext || q.isFetching}
                  onClick={() => setOffset((o) => o + PREVIEW_PAGE)}
                >
                  下一页
                </Button>
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

/**
 * 治理结果指标：放在执行进度下方，数字随进度变化。
 * - 运行中：按阶段进度预览增长
 * - 完成后：用真实结果并播一段补间；前 3 个卡片可点开数据预览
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
  const [previewKind, setPreviewKind] = useState<PreviewKind | null>(null)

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

  const ready = !!jobId && !!q.data && !pending

  if (phase === "idle" && !jobId) return null
  if (q.isError && jobId)
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />

  const cards: {
    label: string
    value: string | number
    kind?: PreviewKind
  }[] = [
    { label: "原始记录", value: total, kind: "input" },
    { label: "合格记录", value: passed, kind: "processed" },
    { label: "隔离记录", value: rejected, kind: "quarantine" },
    {
      label: "通过率",
      value:
        passPct === null
          ? pending
            ? "…"
            : "—"
          : passPct.toFixed(2) + "%",
    },
  ]

  return (
    <div className="space-y-3 border-t pt-3">
      <div className="flex items-center justify-between gap-2">
        <h2 className="text-sm font-medium">治理结果</h2>
        {!q.data && pending && (
          <span className="text-xs text-muted-foreground">统计生成中…</span>
        )}
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {cards.map(({ label, value, kind }) => {
          const clickable = ready && !!kind
          return (
            <div
              key={label}
              className={
                clickable
                  ? "rounded-md border p-3 transition-colors hover:border-foreground/40 hover:bg-muted/40"
                  : "rounded-md border p-3"
              }
            >
              <p className="text-xs text-muted-foreground">{label}</p>
              {clickable ? (
                <button
                  type="button"
                  className="text-left text-2xl tabular-nums underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  onClick={() => setPreviewKind(kind)}
                  title={`预览${label}`}
                >
                  {value}
                </button>
              ) : (
                <p className="text-2xl tabular-nums">{value}</p>
              )}
            </div>
          )
        })}
      </div>
      {jobId && (
        <GirRowsPreviewDialog
          open={!!previewKind}
          onOpenChange={(open) => {
            if (!open) setPreviewKind(null)
          }}
          base={base}
          jobId={jobId}
          kind={previewKind}
        />
      )}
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

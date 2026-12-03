import { useMemo } from "react"
import { Link } from "react-router-dom"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import { useLlmUsage } from "@/hooks/use-system"

function formatInt(n: number) {
  return new Intl.NumberFormat("zh-CN").format(n)
}

function formatMs(ms: number) {
  if (ms < 1000) return `${ms.toFixed(0)} ms`
  return `${(ms / 1000).toFixed(1)} s`
}

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString("zh-CN", { hour12: false })
}

export function LlmUsagePage() {
  const usage = useLlmUsage(100)
  const data = usage.data

  const totals = data?.totals
  const cards = useMemo(() => {
    if (!totals) return []
    return [
      { label: "调用次数", value: formatInt(totals.calls) },
      { label: "Prompt Tokens", value: formatInt(totals.prompt_tokens) },
      { label: "Completion Tokens", value: formatInt(totals.completion_tokens) },
      { label: "Total Tokens", value: formatInt(totals.total_tokens) },
      { label: "累计耗时", value: formatMs(totals.elapsed_ms) },
    ]
  }, [totals])

  return (
    <WorkspaceLayout
      title="模型用量"
      description="每次大模型调用的 Token 消耗记录与汇总（不含原文）"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2">
          <Button
            type="button"
            variant="outline"
            size="sm"
            onClick={() => void usage.refetch()}
            disabled={usage.isFetching}
          >
            {usage.isFetching ? "刷新中…" : "刷新"}
          </Button>
          <Button asChild variant="ghost" size="sm">
            <Link to="/settings/models">模型设置</Link>
          </Button>
        </div>

        {usage.isPending && <LoadingState label="读取 Token 用量" />}
        {usage.isError && (
          <ErrorState error={usage.error} onRetry={() => void usage.refetch()} />
        )}

        {data && (
          <>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              {cards.map((card) => (
                <article key={card.label} className="rounded-md border bg-card p-4">
                  <p className="text-xs text-muted-foreground">{card.label}</p>
                  <p className="mt-2 font-mono text-xl tabular-nums">{card.value}</p>
                </article>
              ))}
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <article className="rounded-md border bg-card p-4">
                <h2 className="text-sm font-medium">按槽位</h2>
                {data.by_slot.length === 0 ? (
                  <p className="mt-3 text-sm text-muted-foreground">暂无调用记录</p>
                ) : (
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs text-muted-foreground">
                        <tr>
                          <th className="py-1.5 pr-3 font-medium">Slot</th>
                          <th className="py-1.5 pr-3 font-medium">次数</th>
                          <th className="py-1.5 pr-3 font-medium">Prompt</th>
                          <th className="py-1.5 pr-3 font-medium">Completion</th>
                          <th className="py-1.5 font-medium">Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.by_slot.map((row) => (
                          <tr key={row.slot} className="border-t">
                            <td className="py-2 pr-3 font-mono text-xs">{row.slot}</td>
                            <td className="py-2 pr-3 tabular-nums">{formatInt(row.calls)}</td>
                            <td className="py-2 pr-3 tabular-nums">
                              {formatInt(row.prompt_tokens)}
                            </td>
                            <td className="py-2 pr-3 tabular-nums">
                              {formatInt(row.completion_tokens)}
                            </td>
                            <td className="py-2 tabular-nums">{formatInt(row.total_tokens)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </article>

              <article className="rounded-md border bg-card p-4">
                <h2 className="text-sm font-medium">按模型</h2>
                {data.by_model.length === 0 ? (
                  <p className="mt-3 text-sm text-muted-foreground">暂无调用记录</p>
                ) : (
                  <div className="mt-3 overflow-x-auto">
                    <table className="w-full text-left text-sm">
                      <thead className="text-xs text-muted-foreground">
                        <tr>
                          <th className="py-1.5 pr-3 font-medium">Provider</th>
                          <th className="py-1.5 pr-3 font-medium">Model</th>
                          <th className="py-1.5 pr-3 font-medium">次数</th>
                          <th className="py-1.5 font-medium">Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {data.by_model.map((row) => (
                          <tr
                            key={`${row.provider}:${row.model}`}
                            className="border-t"
                          >
                            <td className="py-2 pr-3 font-mono text-xs">
                              {row.provider}
                            </td>
                            <td className="py-2 pr-3 font-mono text-xs">{row.model}</td>
                            <td className="py-2 pr-3 tabular-nums">{formatInt(row.calls)}</td>
                            <td className="py-2 tabular-nums">{formatInt(row.total_tokens)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </article>
            </div>

            <article className="rounded-md border bg-card p-4">
              <h2 className="text-sm font-medium">最近调用</h2>
              {data.recent.length === 0 ? (
                <p className="mt-3 text-sm text-muted-foreground">
                  尚无记录。完成一次语义 LLM / Embedding 调用后会出现在这里。
                </p>
              ) : (
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full min-w-[720px] text-left text-sm">
                    <thead className="text-xs text-muted-foreground">
                      <tr>
                        <th className="py-1.5 pr-3 font-medium">时间</th>
                        <th className="py-1.5 pr-3 font-medium">Slot</th>
                        <th className="py-1.5 pr-3 font-medium">Model</th>
                        <th className="py-1.5 pr-3 font-medium">Endpoint</th>
                        <th className="py-1.5 pr-3 font-medium">Prompt</th>
                        <th className="py-1.5 pr-3 font-medium">Completion</th>
                        <th className="py-1.5 pr-3 font-medium">Total</th>
                        <th className="py-1.5 font-medium">耗时</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.recent.map((row) => (
                        <tr key={row.id} className="border-t">
                          <td className="py-2 pr-3 whitespace-nowrap text-xs text-muted-foreground">
                            {formatTime(row.created_at)}
                          </td>
                          <td className="py-2 pr-3 font-mono text-xs">{row.slot}</td>
                          <td className="py-2 pr-3 font-mono text-xs">{row.model}</td>
                          <td className="py-2 pr-3 font-mono text-xs">{row.endpoint}</td>
                          <td className="py-2 pr-3 tabular-nums">
                            {formatInt(row.prompt_tokens)}
                          </td>
                          <td className="py-2 pr-3 tabular-nums">
                            {formatInt(row.completion_tokens)}
                          </td>
                          <td className="py-2 pr-3 tabular-nums">
                            {formatInt(row.total_tokens)}
                          </td>
                          <td className="py-2 tabular-nums text-xs">
                            {formatMs(row.elapsed_ms)}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </article>
          </>
        )}
      </div>
    </WorkspaceLayout>
  )
}

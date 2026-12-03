const COLORS = { train: "#d4d4d8", validation: "#a1a1aa", test: "#71717a" }

export function SplitStack({
  counts,
  trainPercent,
}: {
  counts: Record<string, number>
  trainPercent?: number
}) {
  const total = Math.max(1, (counts.train || 0) + (counts.validation || 0) + (counts.test || 0))
  const rows = [
    { key: "train" as const, label: "训练集", count: counts.train || 0 },
    { key: "validation" as const, label: "验证集", count: counts.validation || 0 },
    { key: "test" as const, label: "测试集", count: counts.test || 0 },
  ]
  return (
    <div className="space-y-3">
      <div className="flex h-7 overflow-hidden rounded-md border border-outline-variant/40">
        {rows.map((r) => {
          const pct = (100 * r.count) / total
          if (pct <= 0) return null
          return (
            <div
              key={r.key}
              className="relative flex items-center justify-center text-[11px] font-medium text-zinc-900 dark:text-zinc-100"
              style={{ width: `${pct}%`, background: COLORS[r.key] }}
              title={`${r.label} ${r.count.toLocaleString()}（${pct.toFixed(1)}%）`}
            >
              {pct >= 10 ? `${Math.round(pct)}%` : null}
            </div>
          )
        })}
      </div>
      {trainPercent != null && (
        <div className="text-xs text-outline">
          配置比例 {trainPercent}% / {((100 - trainPercent) / 2).toFixed(0)}% / {((100 - trainPercent) / 2).toFixed(0)}%
        </div>
      )}
      <div className="grid gap-2 sm:grid-cols-3">
        {rows.map((r) => (
          <div key={r.key} className="rounded-md border border-outline-variant/40 px-3 py-2">
            <div className="flex items-center gap-2 text-[11px] text-outline">
              <span className="inline-block size-2 rounded-sm" style={{ background: COLORS[r.key] }} />
              {r.label}
            </div>
            <div className="text-lg font-semibold tabular-nums text-on-surface">{r.count.toLocaleString()}</div>
            <div className="text-[10px] text-outline">{((100 * r.count) / total).toFixed(1)}%</div>
          </div>
        ))}
      </div>
    </div>
  )
}

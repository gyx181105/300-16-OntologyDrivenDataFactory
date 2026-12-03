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
    { key: "train", label: "训练集", count: counts.train || 0 },
    { key: "validation", label: "验证集", count: counts.validation || 0 },
    { key: "test", label: "测试集", count: counts.test || 0 },
  ] as const
  return (
    <div className="space-y-3">
      <div className="flex h-3 overflow-hidden rounded">
        {rows.map((r) => (
          <div key={r.key} style={{ width: `${(100 * r.count) / total}%`, background: COLORS[r.key] }} title={`${r.label} ${r.count}`} />
        ))}
      </div>
      {trainPercent != null && (
        <div className="text-xs text-outline">配置比例 {trainPercent}% / {(100 - trainPercent) / 2}% / {(100 - trainPercent) / 2}%</div>
      )}
      <div className="grid gap-2 sm:grid-cols-3">
        {rows.map((r) => (
          <div key={r.key} className="rounded-md border border-outline-variant/40 px-3 py-2">
            <div className="text-[11px] text-outline">{r.label}</div>
            <div className="text-lg font-semibold tabular-nums text-on-surface">{r.count.toLocaleString()}</div>
            <div className="text-[10px] text-outline">{((100 * r.count) / total).toFixed(1)}%</div>
          </div>
        ))}
      </div>
    </div>
  )
}

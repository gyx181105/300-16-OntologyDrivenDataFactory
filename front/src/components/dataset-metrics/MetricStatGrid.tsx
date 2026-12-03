function fmt(v: number | null | undefined, kind: "int" | "pct" | "raw" = "int") {
  if (v == null || Number.isNaN(v)) return "未配置"
  if (kind === "pct") return `${(Math.max(0, Math.min(1, v)) * 100).toFixed(1)}%`
  if (kind === "int") return Math.round(v).toLocaleString()
  return String(v)
}

export type MetricStatItem = {
  label: string
  value: number | null | undefined
  en?: string
  kind?: "int" | "pct" | "raw"
}

export function MetricStatGrid({ items }: { items: MetricStatItem[] }) {
  return (
    <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
      {items.map((item) => (
        <div key={item.label} className="rounded-md border border-outline-variant/40 bg-surface-container-lowest px-3 py-2">
          <div className="text-[11px] text-outline">{item.label}</div>
          <div className="mt-1 text-xl font-semibold tabular-nums text-on-surface">{fmt(item.value, item.kind)}</div>
          {item.en && <div className="text-[10px] text-outline">{item.en}</div>}
        </div>
      ))}
    </div>
  )
}

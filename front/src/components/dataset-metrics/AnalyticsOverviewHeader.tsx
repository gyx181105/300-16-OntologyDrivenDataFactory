export function AnalyticsOverviewHeader({
  title = "训练数据集分析总览",
  subtitle,
  version,
  badge,
}: {
  title?: string
  subtitle?: string
  version?: string
  badge?: string | null
}) {
  const line = [subtitle, version].filter(Boolean).join(" / ")
  return (
    <div className="flex flex-wrap items-start justify-between gap-3 rounded-md border border-outline-variant/40 bg-surface-container-lowest px-3 py-3">
      <div className="min-w-0 space-y-1">
        <p className="text-xs uppercase tracking-wide text-outline">Dataset Analytics</p>
        <h2 className="text-lg font-semibold text-on-surface">{title}</h2>
        {line ? <p className="text-sm text-on-surface-variant">{line}</p> : null}
      </div>
      {badge ? (
        <span className="shrink-0 rounded border border-outline-variant/50 px-2 py-0.5 text-xs text-outline">
          {badge}
        </span>
      ) : null}
    </div>
  )
}

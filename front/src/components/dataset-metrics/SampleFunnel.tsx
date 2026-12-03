export function SampleFunnel({
  stages,
}: {
  stages: { stage: string; label: string; count: number }[]
}) {
  const max = Math.max(1, ...stages.map((s) => s.count))
  return (
    <div className="space-y-2">
      {stages.map((s, i) => (
        <div key={s.stage} className="space-y-1">
          <div className="flex justify-between text-xs text-on-surface-variant">
            <span>{s.label}</span>
            <span className="tabular-nums text-on-surface">{s.count.toLocaleString()}</span>
          </div>
          <div className="h-2 rounded bg-surface-container-high/40">
            <div className="h-full rounded bg-zinc-300 dark:bg-zinc-400" style={{ width: `${(100 * s.count) / max}%` }} />
          </div>
          {i < stages.length - 1 && <div className="pl-2 text-[10px] text-outline">↓</div>}
        </div>
      ))}
    </div>
  )
}

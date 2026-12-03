import type { QualityCheck } from "./types"

function clamp01(v: number) {
  return Math.max(0, Math.min(1, v))
}

function pct(v: number | null) {
  if (v == null) return "未配置"
  return `${(clamp01(v) * 100).toFixed(1)}%`
}

export function QualityChecks({ checks }: { checks: QualityCheck[] }) {
  return (
    <div className="space-y-2">
      {checks.map((c) => {
        const ratio = c.value == null ? null : clamp01(c.value)
        return (
          <div key={c.id} className="flex items-center gap-3 text-sm">
            <div className="w-36 shrink-0 text-on-surface-variant sm:w-40">{c.label}</div>
            <div className="h-2 flex-1 overflow-hidden rounded bg-surface-container-high/50">
              {ratio != null ? (
                <div
                  className={`h-full ${c.status === "warn" ? "bg-zinc-400" : "bg-zinc-300 dark:bg-zinc-400"}`}
                  style={{ width: `${ratio * 100}%` }}
                />
              ) : (
                <div className="h-full w-full bg-[repeating-linear-gradient(135deg,transparent,transparent_4px,rgba(113,113,122,.28)_4px,rgba(113,113,122,.28)_8px)]" />
              )}
            </div>
            <div className="w-16 text-right tabular-nums text-foreground">{pct(c.value)}</div>
          </div>
        )
      })}
    </div>
  )
}

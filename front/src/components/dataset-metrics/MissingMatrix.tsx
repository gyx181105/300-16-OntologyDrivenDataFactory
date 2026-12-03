/** Zinc-scale missing matrix — present = light, missing = dark. */

const PRESENT = "#a1a1aa"
const MISSING = "#3f3f46"
const LABEL = "#71717a"

export function MissingMatrix({
  grid,
  features,
  note,
  entityIds,
  sampledRows,
  sampledCols,
}: {
  grid: number[][]
  features: { field_id: string; label: string }[]
  note?: string
  entityIds?: string[]
  sampledRows?: number
  sampledCols?: number
}) {
  if (!grid.length || !features.length) {
    return <p className="text-sm text-on-surface-variant">暂无缺失矩阵</p>
  }

  const rows = grid.length
  const cols = features.length
  // Shrink cells when many features so the full field set stays browsable.
  const cellW = cols > 48 ? 12 : cols > 24 ? 14 : 18
  const cellH = 10
  const gapX = cols > 48 ? 1 : 2
  const gapY = 2
  const labelH = 78
  const labelW = 28
  const width = labelW + cols * (cellW + gapX)
  const height = labelH + rows * (cellH + gapY)
  const sizeNote = note || `全部特征 · 抽样 ${sampledRows ?? rows} 行 × ${sampledCols ?? cols} 列`

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-xs text-outline">按样本 × 特征查看缺失模式（非仅总缺失率）</p>
        <span className="text-[11px] tabular-nums text-outline">{sizeNote}</span>
      </div>
      <div className="overflow-auto rounded-md border border-outline-variant/40 bg-surface-container-lowest p-2">
        <svg width={width} height={height} className="block min-w-full" role="img" aria-label="缺失值矩阵">
          {features.map((f, c) => {
            const x = labelW + c * (cellW + gapX) + cellW / 2
            const short = f.label.length > 6 ? `${f.label.slice(0, 6)}…` : f.label
            return (
              <text
                key={f.field_id}
                x={x}
                y={labelH - 8}
                fill={LABEL}
                fontSize={9}
                textAnchor="start"
                transform={`rotate(-45 ${x} ${labelH - 8})`}
              >
                <title>{f.label}</title>
                {short}
              </text>
            )
          })}
          {grid.map((row, r) => {
            const y = labelH + r * (cellH + gapY)
            const showTick = r === 0 || (r + 1) % 10 === 0 || r === rows - 1
            return (
              <g key={`r-${r}`}>
                {showTick && (
                  <text x={labelW - 4} y={y + cellH - 1} fill={LABEL} fontSize={9} textAnchor="end">
                    {r + 1}
                  </text>
                )}
                {row.map((v, c) => (
                  <rect
                    key={`${r}-${c}`}
                    x={labelW + c * (cellW + gapX)}
                    y={y}
                    width={cellW}
                    height={cellH}
                    rx={1}
                    fill={v ? PRESENT : MISSING}
                    opacity={v ? 0.95 : 0.85}
                  >
                    <title>
                      {`样本 ${r + 1}${entityIds?.[r] ? ` · ${entityIds[r]}` : ""} · ${features[c]?.label || c}: ${
                        v ? "有效观测" : "缺失"
                      }`}
                    </title>
                  </rect>
                ))}
              </g>
            )
          })}
        </svg>
      </div>
      <div className="flex flex-wrap gap-4 text-xs text-on-surface-variant">
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm" style={{ background: PRESENT }} />
          有效观测
        </span>
        <span className="inline-flex items-center gap-1.5">
          <span className="inline-block size-2.5 rounded-sm" style={{ background: MISSING }} />
          缺失值
        </span>
      </div>
    </div>
  )
}

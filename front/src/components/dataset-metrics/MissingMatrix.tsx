export function MissingMatrix({
  grid,
  features,
  note,
}: {
  grid: number[][]
  features: { field_id: string; label: string }[]
  note?: string
}) {
  if (!grid.length || !features.length) {
    return <p className="text-sm text-on-surface-variant">暂无缺失矩阵</p>
  }
  const cell = 10
  const width = features.length * cell
  const height = grid.length * cell
  return (
    <div className="space-y-2">
      {note && <p className="text-xs text-outline">{note}</p>}
      <div className="overflow-auto">
        <svg width={width + 2} height={height + 2} className="rounded border border-outline-variant/40">
          {grid.map((row, r) =>
            row.map((v, c) => (
              <rect
                key={`${r}-${c}`}
                x={c * cell + 1}
                y={r * cell + 1}
                width={cell - 1}
                height={cell - 1}
                fill={v ? "#a1a1aa" : "#3f3f46"}
                opacity={v ? 0.9 : 0.55}
              >
                <title>{`${features[c]?.label || c}: ${v ? "观测" : "缺失"}`}</title>
              </rect>
            )),
          )}
        </svg>
      </div>
      <div className="flex gap-3 text-xs text-on-surface-variant">
        <span className="inline-flex items-center gap-1"><span className="inline-block size-2.5 rounded-sm bg-zinc-400" />有效观测</span>
        <span className="inline-flex items-center gap-1"><span className="inline-block size-2.5 rounded-sm bg-zinc-700" />缺失值</span>
      </div>
      <div className="flex flex-wrap gap-1 text-[10px] text-outline">
        {features.map((f) => (
          <span key={f.field_id} className="rounded border border-outline-variant/40 px-1.5 py-0.5">{f.label}</span>
        ))}
      </div>
    </div>
  )
}

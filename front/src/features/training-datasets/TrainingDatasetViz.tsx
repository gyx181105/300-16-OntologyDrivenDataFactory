import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  XAxis,
  YAxis,
  ZAxis,
} from "recharts"
import { MissingMatrix } from "@/components/dataset-metrics"

export type FieldDensity = {
  thresholds: { dense: number; mid: number }
  bands: { id: string; label: string; count: number; mean_fill: number }[]
  features: {
    feature: string
    label: string
    fill_rate: number
    missing_rate: number
    band: "dense" | "mid" | "sparse" | string
  }[]
  note?: string
}

export type MissingMatrixData = {
  grid: number[][]
  features: { field_id: string; label: string }[]
  entity_ids?: string[]
  sampled_rows?: number
  sampled_cols?: number
  note?: string
}

export type TrainingViz = {
  split_counts: { split: string; count: number }[]
  missing_rates: { feature: string; label: string; missing: number; rate: number }[]
  role_counts: { role: string; count: number }[]
  label_distribution: null | {
    overall: { value: string; count: number }[]
    by_split: Record<string, { value: string; count: number }[]>
  }
  observation_completeness: { mean: number; bins: { label: string; count: number }[] }
  field_density?: FieldDensity
  missing_matrix?: MissingMatrixData | null
  correlation: {
    features: { id: string; label: string }[]
    matrix: number[][]
    top_pairs: { a: string; b: string; corr: number }[]
    note?: string
  }
  pca: {
    points: { x: number; y: number; split: string }[]
    explained_variance: number[]
    features_used: string[]
    note?: string
  }
  importance_proxy: {
    method: string
    items: { feature: string; label: string; score: number }[]
    note?: string
  }
}

/** Build density bands from missing rates when snapshot predates field_density. */
export function densityFromMissingRates(
  missing: { feature: string; label: string; rate: number }[],
  dense = 0.8,
  mid = 0.4,
): FieldDensity {
  const features = missing
    .map((m) => {
      const fill_rate = Math.max(0, Math.min(1, 1 - m.rate))
      const band = fill_rate >= dense ? "dense" : fill_rate >= mid ? "mid" : "sparse"
      return {
        feature: m.feature,
        label: m.label,
        fill_rate,
        missing_rate: m.rate,
        band,
      }
    })
    .sort((a, b) => b.fill_rate - a.fill_rate || a.feature.localeCompare(b.feature))
  const mk = (id: "dense" | "mid" | "sparse", label: string) => {
    const members = features.filter((f) => f.band === id)
    return {
      id,
      label,
      count: members.length,
      mean_fill: members.length ? members.reduce((s, f) => s + f.fill_rate, 0) / members.length : 0,
    }
  }
  return {
    thresholds: { dense, mid },
    bands: [
      mk("dense", `密 ≥${Math.round(dense * 100)}%`),
      mk("mid", `半密 ${Math.round(mid * 100)}–${Math.round(dense * 100)}%`),
      mk("sparse", `稀 <${Math.round(mid * 100)}%`),
    ],
    features,
    note: `临时分档：仅用缺失率 Top ${features.length} 字段，非全量；请重新计算分析指标或重建训练集。`,
  }
}

/** Quiet mono ramp — one ink family, no rainbow. */
const INK = {
  strong: "#d4d4d8",
  mid: "#a1a1aa",
  soft: "#71717a",
  faint: "#52525b",
  grid: "rgba(161,161,170,0.18)",
  axis: "#71717a",
}
const SPLIT_TONE: Record<string, string> = {
  train: INK.strong,
  validation: INK.mid,
  test: INK.soft,
}
const ROLE_TONE = [INK.strong, INK.mid, INK.soft, INK.faint, "#3f3f46", "#27272a"]
const BAND_TONE: Record<string, string> = {
  dense: INK.strong,
  mid: INK.mid,
  sparse: INK.faint,
}

const panel = "border-b border-border/60 py-4 space-y-2"
const title = "text-[13px] font-medium tracking-tight text-foreground"
const meta = "text-[11px] text-muted-foreground"

function pickDensityChartRows(features: FieldDensity["features"], limit = 24) {
  if (features.length <= limit) {
    return [...features].sort((a, b) => a.fill_rate - b.fill_rate || a.feature.localeCompare(b.feature))
  }
  const densest = features.slice(0, Math.ceil(limit / 2))
  const sparsest = features.slice(-Math.floor(limit / 2))
  const seen = new Set<string>()
  const merged = []
  for (const f of [...sparsest, ...densest]) {
    if (seen.has(f.feature)) continue
    seen.add(f.feature)
    merged.push(f)
  }
  return merged.sort((a, b) => a.fill_rate - b.fill_rate || a.feature.localeCompare(b.feature))
}

function corrTone(v: number) {
  const a = Math.min(1, Math.abs(v))
  const base = v >= 0 ? "212,212,216" : "113,113,122"
  return `rgba(${base}, ${0.08 + a * 0.72})`
}

function AxisTick(props: { x?: number; y?: number; payload?: { value?: string | number } }) {
  const { x = 0, y = 0, payload } = props
  return (
    <text x={x} y={y} dy={3} textAnchor="end" fill={INK.axis} fontSize={10}>
      {typeof payload?.value === "number" ? payload.value.toLocaleString() : payload?.value}
    </text>
  )
}

export function TrainingDatasetViz({ viz }: { viz: TrainingViz }) {
  const missingData = viz.missing_rates.slice(0, 10).map((d) => ({
    name: d.label.length > 8 ? `${d.label.slice(0, 8)}…` : d.label,
    full: d.label,
    rate: Math.round(d.rate * 1000) / 10,
  }))
  const importance = viz.importance_proxy.items.slice(0, 10).map((d) => ({
    name: d.label.length > 8 ? `${d.label.slice(0, 8)}…` : d.label,
    full: d.label,
    score: d.score,
  }))
  const densityComplete = Boolean(viz.field_density?.features?.length)
  const density = viz.field_density?.features?.length
    ? viz.field_density
    : densityFromMissingRates(viz.missing_rates)
  const densityChart = pickDensityChartRows(density.features).map((d) => ({
    name: d.label.length > 8 ? `${d.label.slice(0, 8)}…` : d.label,
    full: d.label,
    fill: Math.round(d.fill_rate * 1000) / 10,
    band: d.band,
  }))
  const matrix = viz.correlation.matrix
  const corrFeatures = viz.correlation.features
  const splitTotal = viz.split_counts.reduce((s, d) => s + d.count, 0) || 1
  const featureTotal = density.features.length || 1

  return (
    <div className="w-full space-y-1">
      <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-border/60 pb-3">
        <div className="flex flex-wrap items-baseline gap-3">
          <h4 className="text-sm font-semibold text-foreground">训练集可视化</h4>
          <span className={meta}>
            训练 {viz.split_counts.find((d) => d.split === "train")?.count?.toLocaleString() ?? "—"} · 验证{" "}
            {viz.split_counts.find((d) => d.split === "validation")?.count?.toLocaleString() ?? "—"} · 测试{" "}
            {viz.split_counts.find((d) => d.split === "test")?.count?.toLocaleString() ?? "—"}
          </span>
        </div>
        <p className={meta}>线性近似贡献 · 非正式 SHAP</p>
      </div>

      <div className="grid gap-x-8 gap-y-1 lg:grid-cols-2">
        <section className={panel}>
          <div className="flex items-baseline justify-between gap-2">
            <div className={title}>划分规模</div>
            <div className="flex h-1.5 w-40 overflow-hidden rounded-sm bg-muted">
              {viz.split_counts.map((d) => (
                <div key={d.split} style={{ width: `${(100 * d.count) / splitTotal}%`, background: SPLIT_TONE[d.split] || INK.soft }} />
              ))}
            </div>
          </div>
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={viz.split_counts} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={INK.grid} />
                <XAxis dataKey="split" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis width={44} tick={<AxisTick />} axisLine={false} tickLine={false} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }}
                  formatter={(v) => [Number(v).toLocaleString(), "实体数"]}
                />
                <Bar dataKey="count" radius={[2, 2, 0, 0]} isAnimationActive={false} barSize={28}>
                  {viz.split_counts.map((d) => (
                    <Cell key={d.split} fill={SPLIT_TONE[d.split] || INK.soft} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className={panel}>
          <div className={title}>训练角色构成</div>
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={viz.role_counts} layout="vertical" margin={{ top: 4, right: 8, left: 4, bottom: 0 }}>
                <CartesianGrid horizontal={false} stroke={INK.grid} />
                <XAxis type="number" allowDecimals={false} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="role" width={64} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }} />
                <Bar dataKey="count" radius={[0, 2, 2, 0]} isAnimationActive={false} barSize={14}>
                  {viz.role_counts.map((d, i) => (
                    <Cell key={d.role} fill={ROLE_TONE[i % ROLE_TONE.length]} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className={`${panel} lg:col-span-2`}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div className={title}>数据密度</div>
            <span className={meta}>
              {densityComplete
                ? density.note || "各档数字 = 落入该填充率区间的特征字段数"
                : density.note}
            </span>
          </div>
          <div className="flex h-2 w-full max-w-md overflow-hidden rounded-sm bg-muted">
            {density.bands.map((b) => {
              const share = (100 * b.count) / featureTotal
              return (
                <div
                  key={b.id}
                  title={`${b.label}: ${b.count} 字段 · 占比 ${share.toFixed(1)}%`}
                  style={{
                    width: `${share}%`,
                    background: BAND_TONE[b.id] || INK.soft,
                  }}
                />
              )
            })}
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            {density.bands.map((b) => {
              const share = (100 * b.count) / featureTotal
              return (
                <div key={b.id} className="rounded-md border border-border/60 px-3 py-2">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 text-[11px] text-muted-foreground">
                      <span className="inline-block size-2 rounded-sm" style={{ background: BAND_TONE[b.id] || INK.soft }} />
                      {b.label}
                    </div>
                    <span className="text-[11px] tabular-nums text-muted-foreground">占比 {share.toFixed(1)}%</span>
                  </div>
                  <div className="mt-1 flex items-baseline gap-1.5">
                    <span className="text-xl font-semibold tabular-nums text-foreground">{b.count}</span>
                    <span className={meta}>字段</span>
                  </div>
                  <div className={meta}>均填充 {(b.mean_fill * 100).toFixed(1)}%</div>
                </div>
              )
            })}
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={densityChart} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: 0 }}>
                <CartesianGrid horizontal={false} stroke={INK.grid} />
                <XAxis type="number" unit="%" domain={[0, 100]} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis type="category" dataKey="name" width={72} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }}
                  formatter={(v, _n, item) => [`${v}%`, `填充率 · ${item?.payload?.band || ""}`]}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.full || ""}
                />
                <Bar dataKey="fill" radius={[0, 2, 2, 0]} isAnimationActive={false} barSize={10} maxBarSize={14}>
                  {densityChart.map((d) => (
                    <Cell key={d.full} fill={BAND_TONE[d.band] || INK.mid} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className={meta}>
            图示最多 24 个字段（最密 + 最稀）；合计 {density.features.length} 个字段
            {densityComplete ? "" : "（不完整样本）"}。阈值：密 ≥
            {Math.round(density.thresholds.dense * 100)}% · 半密 ≥{Math.round(density.thresholds.mid * 100)}%。
          </p>
        </section>

        <section className={panel}>
          <div className={title}>特征缺失率</div>
          <div className="h-52">
            {missingData.every((d) => d.rate === 0) ? (
              <p className={`${meta} pt-6`}>所选特征在有效样本上缺失率为 0%</p>
            ) : (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={missingData} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: 0 }}>
                  <CartesianGrid horizontal={false} stroke={INK.grid} />
                  <XAxis type="number" unit="%" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="name" width={68} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }}
                    formatter={(v) => [`${v}%`, "缺失率"]}
                    labelFormatter={(_, payload) => payload?.[0]?.payload?.full || ""}
                  />
                  <Bar dataKey="rate" fill={INK.mid} radius={[0, 2, 2, 0]} isAnimationActive={false} barSize={12} />
                </BarChart>
              </ResponsiveContainer>
            )}
          </div>
        </section>

        <section className={`${panel} lg:col-span-2`}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div className={title}>缺失值矩阵</div>
            <span className={meta}>Missing Value Matrix</span>
          </div>
          {viz.missing_matrix?.grid?.length ? (
            <MissingMatrix
              grid={viz.missing_matrix.grid}
              features={viz.missing_matrix.features}
              note={viz.missing_matrix.note}
              entityIds={viz.missing_matrix.entity_ids}
              sampledRows={viz.missing_matrix.sampled_rows}
              sampledCols={viz.missing_matrix.sampled_cols}
            />
          ) : (
            <p className={meta}>当前快照未包含缺失矩阵，请重新计算分析指标或重建训练集。</p>
          )}
        </section>

        <section className={panel}>
          <div className="flex items-baseline justify-between gap-2">
            <div className={title}>观测完整度</div>
            <span className={meta}>均值 {(viz.observation_completeness.mean * 100).toFixed(1)}%</span>
          </div>
          <div className="h-40">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={viz.observation_completeness.bins} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                <CartesianGrid vertical={false} stroke={INK.grid} />
                <XAxis dataKey="label" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                <YAxis width={44} tick={<AxisTick />} axisLine={false} tickLine={false} allowDecimals={false} />
                <Tooltip contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }} />
                <Bar dataKey="count" fill={INK.strong} radius={[2, 2, 0, 0]} isAnimationActive={false} barSize={28} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        {viz.label_distribution && (
          <section className={panel}>
            <div className={title}>标签分布</div>
            <div className="h-40">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={viz.label_distribution.overall} margin={{ top: 4, right: 4, left: 0, bottom: 0 }}>
                  <CartesianGrid vertical={false} stroke={INK.grid} />
                  <XAxis dataKey="value" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis width={44} tick={<AxisTick />} axisLine={false} tickLine={false} allowDecimals={false} />
                  <Tooltip contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }} />
                  <Bar dataKey="count" fill={INK.strong} radius={[2, 2, 0, 0]} isAnimationActive={false} barSize={24} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
        )}

        <section className={panel}>
          <div className={title}>特征贡献近似</div>
          <p className={meta}>{viz.importance_proxy.note}</p>
          <div className="h-52">
            {importance.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={importance} layout="vertical" margin={{ top: 4, right: 12, left: 4, bottom: 0 }}>
                  <CartesianGrid horizontal={false} stroke={INK.grid} />
                  <XAxis type="number" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis type="category" dataKey="name" width={68} tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }}
                    labelFormatter={(_, payload) => payload?.[0]?.payload?.full || ""}
                  />
                  <Bar dataKey="score" fill={INK.strong} radius={[0, 2, 2, 0]} isAnimationActive={false} barSize={12} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <p className={`${meta} pt-6`}>当前字段无法计算近似贡献</p>
            )}
          </div>
        </section>

        <section className={`${panel} lg:col-span-2`}>
          <div className={title}>相关矩阵</div>
          <p className={meta}>{viz.correlation.note} · 相关≠因果</p>
          {corrFeatures.length >= 2 ? (
            <div className="overflow-auto pt-1">
              <table className="min-w-max border-collapse text-[10px]">
                <thead>
                  <tr>
                    <th className="p-1" />
                    {corrFeatures.map((f) => (
                      <th key={f.id} className="max-w-12 truncate p-1 font-normal text-muted-foreground" title={f.label}>
                        {f.label.slice(0, 5)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {corrFeatures.map((row, i) => (
                    <tr key={row.id}>
                      <th className="max-w-16 truncate p-1 text-left font-normal text-muted-foreground" title={row.label}>
                        {row.label.slice(0, 7)}
                      </th>
                      {matrix[i]?.map((v, j) => (
                        <td
                          key={`${i}-${j}`}
                          className="min-w-8 p-1 text-center tabular-nums text-foreground/90"
                          style={{ background: corrTone(v) }}
                          title={`${corrFeatures[i].label} × ${corrFeatures[j].label} = ${v}`}
                        >
                          {v.toFixed(2)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className={meta}>数值字段不足</p>
          )}
        </section>

        <section className={`${panel} lg:col-span-2 border-b-0`}>
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div className={title}>PCA 散点</div>
            <span className={meta}>
              {viz.pca.explained_variance.length
                ? `解释方差 ${viz.pca.explained_variance.map((v) => `${(v * 100).toFixed(1)}%`).join(" / ")}`
                : viz.pca.note}
            </span>
          </div>
          <div className="flex gap-3 text-[11px] text-muted-foreground">
            {(["train", "validation", "test"] as const).map((s) => (
              <span key={s} className="inline-flex items-center gap-1.5">
                <span className="inline-block size-2 rounded-sm" style={{ background: SPLIT_TONE[s] }} />
                {s}
              </span>
            ))}
          </div>
          <div className="h-64">
            {viz.pca.points.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <ScatterChart margin={{ top: 8, right: 8, left: 0, bottom: 4 }}>
                  <CartesianGrid stroke={INK.grid} />
                  <XAxis type="number" dataKey="x" name="PC1" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <YAxis type="number" dataKey="y" name="PC2" tick={{ fill: INK.axis, fontSize: 10 }} axisLine={false} tickLine={false} />
                  <ZAxis range={[20, 20]} />
                  <Tooltip
                    cursor={{ strokeDasharray: "3 3", stroke: INK.faint }}
                    contentStyle={{ background: "hsl(var(--card))", border: "1px solid hsl(var(--border))", fontSize: 12 }}
                  />
                  {(["train", "validation", "test"] as const).map((split) => (
                    <Scatter
                      key={split}
                      name={split}
                      data={viz.pca.points.filter((p) => p.split === split)}
                      fill={SPLIT_TONE[split]}
                      fillOpacity={0.75}
                      isAnimationActive={false}
                    />
                  ))}
                </ScatterChart>
              </ResponsiveContainer>
            ) : (
              <p className={`${meta} pt-6`}>数值字段不足，无法做 PCA</p>
            )}
          </div>
        </section>
      </div>
    </div>
  )
}

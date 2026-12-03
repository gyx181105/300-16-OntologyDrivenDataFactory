import { useMemo } from "react"
import {
  Bar,
  BarChart,
  CartesianGrid,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts"

type HistogramBin = { bin_start: number; bin_end: number; count: number }
type CategoryBin = { value: string; count: number }

export type FeatureDistribution = {
  field_id: string
  label: string
  kind: string
  observed: number
  missing: number
  missing_rate: number
  stats?: Record<string, number> | null
  histogram?: HistogramBin[]
  categories?: CategoryBin[]
  cardinality?: number
  length_stats?: Record<string, number>
  requested_field_id?: string | null
  resolved_from_fallback?: boolean
}

export type FeatureCatalogItem = {
  field_id: string
  label: string
  name?: string
  kind: string
  training_role: string
}

function fmtBin(start: number, end: number, isLast: boolean) {
  const a = Number.isInteger(start) ? String(start) : start.toFixed(1).replace(/\.0$/, "")
  const b = Number.isInteger(end) ? String(end) : end.toFixed(1).replace(/\.0$/, "")
  if (isLast) return `${a}–${b}`
  return `${a}–${b}`
}

const control = "rounded-md border border-outline-variant/60 bg-surface-container-lowest px-3 py-2 text-sm"
const panel = "rounded-md border border-outline-variant/40 bg-surface-container-lowest p-3 space-y-3"

export function FeatureDistributionPanel({
  distribution,
  catalog,
  selectedId,
  onSelect,
  canRefresh = false,
  busy = false,
  onRefresh,
}: {
  distribution: FeatureDistribution
  catalog: FeatureCatalogItem[]
  selectedId: string
  onSelect: (fieldId: string) => void
  canRefresh?: boolean
  busy?: boolean
  onRefresh?: () => void
}) {
  const chartData = useMemo(() => {
    if (distribution.histogram?.length) {
      const bins = distribution.histogram
      return bins.map((b, i) => ({
        name: fmtBin(b.bin_start, b.bin_end, i === bins.length - 1),
        count: b.count,
        full: `${b.bin_start} – ${b.bin_end}`,
      }))
    }
    if (distribution.categories?.length) {
      return distribution.categories.map((c) => ({
        name: c.value.length > 14 ? `${c.value.slice(0, 14)}…` : c.value,
        count: c.count,
        full: c.value,
      }))
    }
    return []
  }, [distribution])

  const selected = catalog.find((f) => f.field_id === selectedId)
  const subtitle = [distribution.label, distribution.kind].filter(Boolean).join(" · ")

  return (
    <div className="space-y-3">
      <div className="space-y-1">
        <div className="flex flex-wrap items-baseline gap-2">
          <h3 className="text-base font-semibold text-on-surface">特征分布分析</h3>
          <span className="text-xs uppercase tracking-wide text-outline">Feature Distribution</span>
        </div>
        <p className="text-sm text-on-surface-variant">
          选择任意训练特征，系统按字段类型自动生成分布图（数值直方图 / 类别柱状图）。
        </p>
      </div>

      <section className={panel}>
        <div className="flex flex-wrap items-end gap-2">
          <label className="space-y-1 text-sm">
            <span className="text-xs text-outline">特征</span>
            <select
              className={`${control} min-w-[200px]`}
              value={selectedId}
              disabled={busy}
              onChange={(e) => onSelect(e.target.value)}
              aria-label="分析特征"
            >
              {catalog.map((f) => (
                <option key={f.field_id} value={f.field_id}>
                  {f.label}
                </option>
              ))}
            </select>
          </label>
          {canRefresh && onRefresh && (
            <button type="button" className={control} disabled={busy} onClick={onRefresh}>
              {busy ? "计算中…" : "刷新分布"}
            </button>
          )}
        </div>
        <p className="text-xs text-outline">
          {busy ? "正在切换特征…" : subtitle}
          {!busy && selected?.training_role ? ` · ${selected.training_role}` : ""}
        </p>
        {!busy && distribution.cardinality === 1 && (
          <p className="text-xs text-on-surface-variant">
            该特征在有效样本中仅有 1 个取值，因此柱状图只显示一根柱（不是切换失败）。
          </p>
        )}
        {!busy && distribution.resolved_from_fallback && (
          <p role="alert" className="text-xs text-error">
            请求的特征未命中分析列表，已回退到「{distribution.label}」。
          </p>
        )}

        <div className="grid gap-2 sm:grid-cols-3">
          <div className="rounded-md border border-outline-variant/40 px-3 py-2">
            <div className="text-[11px] text-outline">观测数量</div>
            <div className="text-xl font-semibold tabular-nums text-on-surface">
              {distribution.observed.toLocaleString()}
            </div>
          </div>
          <div className="rounded-md border border-outline-variant/40 px-3 py-2">
            <div className="text-[11px] text-outline">缺失率</div>
            <div className="text-xl font-semibold tabular-nums text-on-surface">
              {(distribution.missing_rate * 100).toFixed(1)}%
            </div>
          </div>
          <div className="rounded-md border border-outline-variant/40 px-3 py-2">
            <div className="text-[11px] text-outline">数据类型</div>
            <div className="text-xl font-semibold text-on-surface">{distribution.kind}</div>
          </div>
        </div>

        {distribution.stats && (
          <p className="text-xs text-on-surface-variant">
            mean {distribution.stats.mean} · median {distribution.stats.median} · std {distribution.stats.std}
            {" · "}min {distribution.stats.min} · max {distribution.stats.max}
          </p>
        )}

        <div className="h-72" key={`${distribution.field_id}-${distribution.kind}-${chartData.length}`}>
          {chartData.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 18, right: 8, left: 0, bottom: 8 }}>
                <CartesianGrid vertical={false} stroke="currentColor" className="text-outline-variant/40" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} interval={0} angle={chartData.length > 8 ? -25 : 0} textAnchor={chartData.length > 8 ? "end" : "middle"} height={chartData.length > 8 ? 48 : 28} />
                <YAxis allowDecimals={false} width={44} tick={{ fontSize: 11 }} />
                <Tooltip
                  formatter={(v) => [Number(v).toLocaleString(), "样本数"]}
                  labelFormatter={(_, payload) => payload?.[0]?.payload?.full || ""}
                />
                <Bar dataKey="count" fill="#d4d4d8" radius={[2, 2, 0, 0]} isAnimationActive={false} maxBarSize={48}>
                  <LabelList dataKey="count" position="top" className="fill-on-surface" style={{ fontSize: 10 }} formatter={(v: number) => v.toLocaleString()} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <p className="pt-8 text-center text-sm text-on-surface-variant">该特征暂无可用分布</p>
          )}
        </div>
      </section>
    </div>
  )
}

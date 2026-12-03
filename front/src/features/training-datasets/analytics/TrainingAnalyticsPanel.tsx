import { useEffect, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts"
import { apiClient } from "@/api/client"
import {
  MetricStatGrid,
  MissingMatrix,
  QualityChecks,
  SampleFunnel,
  SplitStack,
  UnconfiguredState,
  type MetricsSnapshot,
} from "@/components/dataset-metrics"

type Field = { field_id: string; label: string; name: string; role: string }

const TABS = [
  { id: "overview", label: "总览" },
  { id: "features", label: "特征分析" },
  { id: "quality", label: "数据质量" },
  { id: "text", label: "病历文本" },
  { id: "temporal", label: "时序分析" },
  { id: "labels", label: "标签分析" },
  { id: "multimodal", label: "多模态" },
  { id: "preview", label: "样本预览" },
] as const

const control = "rounded-md border border-outline-variant/60 bg-surface-container-lowest px-3 py-2 text-sm"
const panel = "rounded-md border border-outline-variant/40 bg-surface-container-lowest p-3 space-y-3"
const primaryBtn = "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-40"

function preferEntity(fields: Field[]) {
  const hit = fields.find((f) => /患者唯一标识|patient_sn|patient_id/i.test(`${f.label} ${f.name}`))
  return hit?.field_id || fields.find((f) => f.role === "none")?.field_id || fields[0]?.field_id || ""
}

export function TrainingAnalyticsPanel({ projectId, datasetId }: { projectId: string; datasetId: string }) {
  const base = `/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/training`
  const [tab, setTab] = useState<(typeof TABS)[number]["id"]>("overview")
  const [mode, setMode] = useState<"static" | "self_supervised" | "supervised">("static")
  const [entity, setEntity] = useState("")
  const [features, setFeatures] = useState<string[]>([])
  const [label, setLabel] = useState("")
  const [focus, setFocus] = useState("")
  const [ratio, setRatio] = useState(70)

  const configQuery = useQuery({
    queryKey: [base, "config", "analytics"],
    queryFn: async () => (await apiClient.get<{ fields: Field[] }>(`${base}/config`)).data,
  })
  const fields = configQuery.data?.fields ?? []

  useEffect(() => {
    if (!fields.length || entity) return
    const e = preferEntity(fields)
    setEntity(e)
    setFeatures((prev) => {
      if (prev.length) return prev
      return fields.filter((f) => f.field_id !== e && f.role !== "anchor").map((f) => f.field_id).slice(0, 24)
    })
  }, [fields, entity])

  const baseBody = () => ({
    mode,
    entity_field: entity,
    features,
    label: mode === "supervised" ? label || null : null,
    train_percent: ratio,
    focus_feature: focus || features[0] || null,
  })

  const analytics = useMutation({
    mutationFn: async (override?: Partial<ReturnType<typeof baseBody>>) =>
      (await apiClient.post<MetricsSnapshot>(`${base}/analytics`, { ...baseBody(), ...override })).data,
  })
  const snap = analytics.data

  return (
    <div className="w-full space-y-4 px-1">
      <section className={panel}>
        <div className="flex flex-wrap items-end justify-between gap-3">
          <div>
            <p className="text-xs uppercase tracking-wide text-outline">Dataset Analytics</p>
            <h2 className="text-lg font-semibold text-on-surface">训练数据集分析</h2>
            <p className="mt-1 text-sm text-on-surface-variant">
              回答三个问题：能不能训练、是否可靠、能支持什么模型。无病历/影像/时序时显示未配置，不用模拟值。
            </p>
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <select className={control} value={mode} onChange={(e) => setMode(e.target.value as typeof mode)} aria-label="分析模式">
            <option value="static">静态特征</option>
            <option value="self_supervised">自监督</option>
            <option value="supervised">监督学习</option>
          </select>
          <select className={control} value={entity} onChange={(e) => setEntity(e.target.value)} aria-label="实体标识">
            <option value="">实体标识</option>
            {fields.map((f) => (
              <option key={f.field_id} value={f.field_id}>{f.label}</option>
            ))}
          </select>
          {mode === "supervised" && (
            <select className={control} value={label} onChange={(e) => setLabel(e.target.value)} aria-label="标签">
              <option value="">标签字段</option>
              {fields.filter((f) => f.field_id !== entity).map((f) => (
                <option key={f.field_id} value={f.field_id}>{f.label}</option>
              ))}
            </select>
          )}
          <label className="flex items-center gap-2 text-sm text-on-surface-variant">
            训练比例
            <input type="range" min={50} max={90} step={5} value={ratio} onChange={(e) => setRatio(Number(e.target.value))} />
            {ratio}%
          </label>
          <button
            type="button"
            className={primaryBtn}
            disabled={!entity || features.length === 0 || analytics.isPending || (mode === "supervised" && !label)}
            onClick={() => analytics.mutate()}
          >
            {analytics.isPending ? "计算指标…" : "计算分析指标"}
          </button>
          <button
            type="button"
            className={control}
            onClick={() => {
              const e = entity || preferEntity(fields)
              setEntity(e)
              setFeatures(fields.filter((f) => f.field_id !== e && f.role !== "anchor").map((f) => f.field_id).slice(0, 48))
            }}
          >
            使用已确认特征（最多 48）
          </button>
        </div>
        <p className="text-xs text-outline">已选特征 {features.length} · 仅 confirmed 字段参与 Metrics Engine</p>
        {analytics.isError && <p role="alert" className="text-sm text-error">{analytics.error.message}</p>}
      </section>

      <div className="flex flex-wrap gap-1 border-b border-outline-variant/40 pb-2">
        {TABS.map((t) => (
          <button
            key={t.id}
            type="button"
            onClick={() => setTab(t.id)}
            className={`rounded-md px-3 py-1.5 text-sm ${tab === t.id ? "bg-primary/10 text-primary" : "text-on-surface-variant hover:bg-surface-container-low/50"}`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {!snap && (
        <div className="rounded-md border border-dashed border-outline-variant/50 px-4 py-10 text-center text-sm text-on-surface-variant">
          选择实体与特征后点击「计算分析指标」。第一版优先真实统计；病历/时序/多模态未接入时显示未配置。
        </div>
      )}

      {snap && tab === "overview" && (
        <div className="space-y-4">
          <MetricStatGrid
            items={[
              { label: "原始记录", en: "Source Records", value: snap.overview.source_records },
              { label: "有效训练样本", en: "Valid Samples", value: snap.overview.valid_samples },
              { label: "独立患者", en: "Unique Entities", value: snap.overview.unique_entities },
              { label: "训练特征", en: "Features", value: snap.overview.feature_count },
              { label: "病历文档", en: "Clinical Documents", value: snap.overview.clinical_documents },
              { label: "数据完整率", en: "Completeness", value: snap.overview.completeness, kind: "pct" },
            ]}
          />
          <div className="grid gap-3 lg:grid-cols-2">
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">训练集划分</h3>
              <SplitStack counts={snap.overview.split_counts} trainPercent={snap.overview.train_percent} />
            </section>
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">训练数据质量检查</h3>
              <QualityChecks checks={snap.quality.checks} />
            </section>
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">样本构建漏斗</h3>
              <SampleFunnel stages={snap.funnel} />
              <p className="text-xs text-outline">转化率 {(snap.overview.conversion_rate * 100).toFixed(1)}%（生产效率参考，非质量总分）</p>
            </section>
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">安全启发式</h3>
              <p className="text-sm text-on-surface">疑似身份字段 {snap.safety.identity_risk_count}</p>
              <p className="text-xs text-outline">{snap.safety.note}</p>
              <div className="mt-2 space-y-1 text-xs text-on-surface-variant">
                {snap.safety.identity_like_fields.slice(0, 8).map((f) => (
                  <div key={f.field_id}>{f.label}</div>
                ))}
                {!snap.safety.identity_like_fields.length && <div>未检出明显身份字段名</div>}
              </div>
            </section>
          </div>
        </div>
      )}

      {snap && tab === "features" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-2">
            <select
              className={control}
              value={focus || snap.feature_distribution.field_id}
              onChange={(e) => {
                const next = e.target.value
                setFocus(next)
                analytics.mutate({ focus_feature: next })
              }}
              aria-label="分析特征"
            >
              {snap.feature_catalog.map((f) => (
                <option key={f.field_id} value={f.field_id}>{f.label} · {f.kind}</option>
              ))}
            </select>
            <button type="button" className={control} onClick={() => analytics.mutate({ focus_feature: focus || snap.feature_distribution.field_id })}>刷新该特征分布</button>
          </div>
          <div className="grid gap-2 sm:grid-cols-3">
            <div className="rounded-md border border-outline-variant/40 px-3 py-2">
              <div className="text-[11px] text-outline">观测数量</div>
              <div className="text-xl font-semibold tabular-nums">{snap.feature_distribution.observed.toLocaleString()}</div>
            </div>
            <div className="rounded-md border border-outline-variant/40 px-3 py-2">
              <div className="text-[11px] text-outline">缺失率</div>
              <div className="text-xl font-semibold tabular-nums">{(snap.feature_distribution.missing_rate * 100).toFixed(1)}%</div>
            </div>
            <div className="rounded-md border border-outline-variant/40 px-3 py-2">
              <div className="text-[11px] text-outline">数据类型</div>
              <div className="text-xl font-semibold">{snap.feature_distribution.kind}</div>
            </div>
          </div>
          <p className="text-sm text-on-surface-variant">
            {snap.feature_distribution.label}
            {snap.feature_distribution.stats
              ? ` · mean ${snap.feature_distribution.stats.mean} · median ${snap.feature_distribution.stats.median} · std ${snap.feature_distribution.stats.std}`
              : ""}
          </p>
          <section className={panel}>
            <h3 className="text-sm font-medium text-on-surface">特征分布</h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={
                    snap.feature_distribution.histogram?.map((b) => ({
                      name: `${b.bin_start}`,
                      count: b.count,
                    })) ||
                    snap.feature_distribution.categories?.map((c) => ({
                      name: c.value.length > 12 ? `${c.value.slice(0, 12)}…` : c.value,
                      count: c.count,
                    })) ||
                    []
                  }
                >
                  <CartesianGrid vertical={false} stroke="currentColor" className="text-outline-variant/40" />
                  <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                  <YAxis allowDecimals={false} width={40} tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Bar dataKey="count" fill="#d4d4d8" radius={[2, 2, 0, 0]} isAnimationActive={false} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>
          {snap.correlation && (
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">Top 相关对</h3>
              <p className="text-xs text-outline">{snap.correlation.note} · 相关性≠因果</p>
              <div className="flex flex-wrap gap-2 text-xs">
                {snap.correlation.top_pairs.slice(0, 10).map((p) => (
                  <span key={`${p.a}-${p.b}`} className="rounded border border-outline-variant/40 px-2 py-1 text-on-surface-variant">
                    {p.a} × {p.b} · {p.corr}
                  </span>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      {snap && tab === "quality" && (
        <div className="grid gap-3 lg:grid-cols-2">
          <section className={panel}>
            <h3 className="text-sm font-medium text-on-surface">缺失值矩阵</h3>
            <MissingMatrix grid={snap.missing_matrix.grid} features={snap.missing_matrix.features} note={snap.missing_matrix.note} />
          </section>
          <section className={panel}>
            <h3 className="text-sm font-medium text-on-surface">缺失率最高的特征</h3>
            <div className="space-y-2">
              {snap.missing_rank.slice(0, 10).map((r) => (
                <div key={r.feature} className="flex items-center gap-2 text-sm">
                  <div className="w-28 truncate text-on-surface-variant">{r.label}</div>
                  <div className="h-2 flex-1 rounded bg-surface-container-high/40">
                    <div className="h-full rounded bg-zinc-400" style={{ width: `${Math.min(100, r.rate * 100)}%` }} />
                  </div>
                  <div className="w-14 text-right tabular-nums">{(r.rate * 100).toFixed(1)}%</div>
                </div>
              ))}
            </div>
          </section>
          <section className={`${panel} lg:col-span-2`}>
            <h3 className="text-sm font-medium text-on-surface">质量检查</h3>
            <QualityChecks checks={snap.quality.checks} />
          </section>
        </div>
      )}

      {snap && tab === "text" && (
        <UnconfiguredState title="病历文本分析" reason={snap.clinical_text.reason} />
      )}
      {snap && tab === "temporal" && (
        <UnconfiguredState title="时间序列分析" reason={snap.temporal.reason} />
      )}
      {snap && tab === "labels" && (
        snap.label.available && snap.label.metrics ? (
          <div className="space-y-4">
            <MetricStatGrid
              items={[
                { label: "有效标签覆盖率", value: snap.label.metrics.coverage, kind: "pct" },
                { label: "已知标签样本", value: snap.label.metrics.known_samples },
                { label: "结局未知", value: snap.label.metrics.unknown_samples },
              ]}
            />
            <p className="text-xs text-outline">{snap.label.metrics.note}</p>
            <section className={panel}>
              <h3 className="text-sm font-medium text-on-surface">标签分布</h3>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={snap.label.metrics.class_counts.slice(0, 12)}>
                    <CartesianGrid vertical={false} stroke="currentColor" className="text-outline-variant/40" />
                    <XAxis dataKey="value" tick={{ fontSize: 10 }} />
                    <YAxis allowDecimals={false} width={40} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#d4d4d8" radius={[2, 2, 0, 0]} isAnimationActive={false} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>
        ) : (
          <UnconfiguredState title="标签与样本均衡分析" reason={snap.label.reason} />
        )
      )}
      {snap && tab === "multimodal" && (
        <UnconfiguredState title="多模态数据覆盖分析" reason={snap.multimodal.reason} />
      )}
      {snap && tab === "preview" && (
        <section className={panel}>
          <h3 className="text-sm font-medium text-on-surface">特征目录预览</h3>
          <div className="max-h-96 overflow-auto">
            <table className="w-full text-left text-sm">
              <thead className="sticky top-0 bg-surface-container-low text-xs text-outline">
                <tr>
                  <th className="px-2 py-1">字段</th>
                  <th className="px-2 py-1">类型</th>
                  <th className="px-2 py-1">角色</th>
                </tr>
              </thead>
              <tbody>
                {snap.feature_catalog.map((f) => (
                  <tr key={f.field_id} className="border-t border-outline-variant/30">
                    <td className="px-2 py-1">{f.label}<div className="font-mono text-[10px] text-outline">{f.name}</div></td>
                    <td className="px-2 py-1 text-on-surface-variant">{f.kind}</td>
                    <td className="px-2 py-1 text-on-surface-variant">{f.training_role}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {snap.notes?.length ? (
            <ul className="list-disc space-y-1 pl-5 text-xs text-outline">
              {snap.notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          ) : null}
        </section>
      )}
    </div>
  )
}

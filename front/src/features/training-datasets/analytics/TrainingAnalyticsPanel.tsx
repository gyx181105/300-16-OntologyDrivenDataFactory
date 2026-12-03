import { useEffect, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import type { MetricsSnapshot } from "@/components/dataset-metrics"
import { useDatasets } from "@/hooks/use-datasets"
import { MetricsSnapshotViewer } from "./MetricsSnapshotViewer"

type Field = { field_id: string; label: string; name: string; role: string }

const control = "rounded-md border border-outline-variant/60 bg-surface-container-lowest px-3 py-2 text-sm"
const panel = "rounded-md border border-outline-variant/40 bg-surface-container-lowest p-3 space-y-3"
const primaryBtn = "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-40"

function preferEntity(fields: Field[]) {
  const hit = fields.find((f) => /患者唯一标识|patient_sn|patient_id/i.test(`${f.label} ${f.name}`))
  return hit?.field_id || fields.find((f) => f.role === "none")?.field_id || fields[0]?.field_id || ""
}

export function TrainingAnalyticsPanel({ projectId, datasetId }: { projectId: string; datasetId: string }) {
  const base = `/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/training`
  const [mode, setMode] = useState<"static" | "self_supervised" | "supervised">("static")
  const [entity, setEntity] = useState("")
  const [features, setFeatures] = useState<string[]>([])
  const [label, setLabel] = useState("")
  const [focus, setFocus] = useState("")
  const [ratio, setRatio] = useState(70)
  const datasets = useDatasets(projectId)
  const dataset = datasets.data?.find((d) => d.id === datasetId)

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

      {!snap && (
        <div className="rounded-md border border-dashed border-outline-variant/50 px-4 py-10 text-center text-sm text-on-surface-variant">
          选择实体与特征后点击「计算分析指标」。第一版优先真实统计；病历/时序/多模态未接入时显示未配置。
        </div>
      )}

      {snap && (
        <MetricsSnapshotViewer
          snap={snap}
          overviewMeta={{
            title: "训练数据集分析总览",
            subtitle: dataset?.name || datasetId,
            version: snap.version,
            badge: snap.mode === "preview" || snap.notes?.some((n) => /演示|demo/i.test(n)) ? "演示数据" : null,
          }}
          onFocusFeature={async (fieldId) => {
            setFocus(fieldId)
            return analytics.mutateAsync({ focus_feature: fieldId })
          }}
        />
      )}
    </div>
  )
}

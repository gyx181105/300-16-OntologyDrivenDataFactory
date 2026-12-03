import { Link, useNavigate, useParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { env } from "@/config/env"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { WorkspaceScopeSelects } from "@/components/common/WorkspaceScopeSelects"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { useDatasets } from "@/hooks/use-datasets"
import {
  MetricStatGrid,
  MissingMatrix,
  QualityChecks,
  SampleFunnel,
  SplitStack,
  type MetricsSnapshot,
} from "@/components/dataset-metrics"

type BuildDetail = {
  id: string
  name: string
  mode: string
  status: string
  package_bytes: number
  created_at?: string | null
  summary: Record<string, unknown>
  config: Record<string, unknown>
  metrics: MetricsSnapshot
  error_message?: string | null
}

const control = "rounded-md border border-outline-variant/60 bg-surface-container-lowest px-3 py-2 text-sm"
const primaryBtn = "rounded-md bg-primary px-4 py-2 text-sm font-medium text-primary-foreground disabled:opacity-40"
const panel = "rounded-md border border-outline-variant/40 bg-surface-container-lowest p-4 space-y-3"

export function TrainingBuildDetailPage({ mode }: { mode: "detail" | "quality" }) {
  const { buildId = "" } = useParams()
  const navigate = useNavigate()
  const projectId = useWorkspaceStore((s) => s.projectId)
  const datasetId = useWorkspaceStore((s) => s.datasetId)
  const datasets = useDatasets(projectId || "")
  const scoped = Boolean(projectId && datasetId && datasets.data?.some((d) => d.id === datasetId))

  const base =
    projectId && datasetId
      ? `/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/training/builds`
      : ""

  const detail = useQuery({
    queryKey: [base, buildId],
    enabled: !!base && !!buildId && scoped,
    queryFn: async () => (await apiClient.get<BuildDetail>(`${base}/${encodeURIComponent(buildId)}`)).data,
  })

  const download = useMutation({
    mutationFn: async () => {
      const res = await apiClient.get(`${base}/${encodeURIComponent(buildId)}/download`, {
        responseType: "blob",
        timeout: env.uploadTimeout,
      })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement("a")
      a.href = url
      a.download = `${detail.data?.name || buildId}.zip`
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
  })

  const metrics = detail.data?.metrics
  const title = mode === "quality" ? "质量指标" : "训练集详情"

  return (
    <WorkspaceLayout
      title={title}
      description={detail.data?.name || "查看已保存训练集"}
      toolbar={<WorkspaceScopeSelects />}
    >
      <div className="mb-3 flex flex-wrap items-center gap-2 px-1">
        <Link to="/training-builds" className={control}>返回训练列表</Link>
        {mode === "detail" ? (
          <Link to={`/training-builds/${encodeURIComponent(buildId)}/quality`} className={control}>质量指标</Link>
        ) : (
          <Link to={`/training-builds/${encodeURIComponent(buildId)}`} className={control}>看详情</Link>
        )}
        <button type="button" className={primaryBtn} disabled={!detail.data || download.isPending} onClick={() => download.mutate()}>
          {download.isPending ? "下载中…" : "下载 ZIP"}
        </button>
        {download.isError && <span className="text-sm text-error">{download.error.message}</span>}
      </div>

      {!scoped && (
        <div className="rounded-md border border-dashed border-outline-variant/50 px-4 py-10 text-center text-sm text-on-surface-variant">
          请先在顶部选择项目与数据集，再查看该训练集。
        </div>
      )}

      {scoped && detail.isPending && <p className="px-1 text-sm text-on-surface-variant">读取详情…</p>}
      {scoped && detail.isError && (
        <p role="alert" className="px-1 text-sm text-error">
          {detail.error.message}
          <button type="button" className={`${control} ml-2`} onClick={() => navigate("/training-builds")}>回列表</button>
        </p>
      )}

      {scoped && detail.data && metrics && mode === "detail" && (
        <div className="space-y-4 px-1">
          <section className={panel}>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-semibold text-on-surface">{detail.data.name}</h2>
              <span className="rounded border border-outline-variant/50 px-2 py-0.5 text-xs text-outline">{detail.data.status}</span>
              <span className="text-xs text-outline">{detail.data.mode}</span>
            </div>
            {detail.data.error_message && (
              <p role="alert" className="rounded-md border border-error/40 bg-error-container px-3 py-2 text-sm text-on-error-container">
                {detail.data.error_message}
              </p>
            )}
          </section>
          <MetricStatGrid
            items={[
              { label: "原始记录", value: metrics.overview.source_records },
              { label: "有效样本", value: metrics.overview.valid_samples },
              { label: "独立实体", value: metrics.overview.unique_entities },
              { label: "特征数", value: metrics.overview.feature_count },
              { label: "完整率", value: metrics.overview.completeness, kind: "pct" },
              { label: "包大小(B)", value: detail.data.package_bytes },
            ]}
          />
          <div className="grid gap-3 lg:grid-cols-2">
            <section className={panel}>
              <h3 className="text-sm font-medium">划分</h3>
              <SplitStack counts={metrics.overview.split_counts} trainPercent={metrics.overview.train_percent} />
            </section>
            <section className={panel}>
              <h3 className="text-sm font-medium">样本漏斗</h3>
              <SampleFunnel stages={metrics.funnel} />
            </section>
          </div>
          <section className={panel}>
            <h3 className="text-sm font-medium">配置摘要</h3>
            <pre className="overflow-auto rounded-md border border-outline-variant/40 bg-surface-container-low/30 p-3 text-xs text-on-surface-variant">
              {JSON.stringify(
                {
                  mode: detail.data.mode,
                  entity_field: detail.data.config.entity_field,
                  feature_count: (detail.data.config.features as string[] | undefined)?.length,
                  label: detail.data.config.label,
                  train_percent: detail.data.config.train_percent,
                },
                null,
                2,
              )}
            </pre>
          </section>
        </div>
      )}

      {scoped && detail.data && metrics && mode === "quality" && (
        <div className="space-y-4 px-1">
          <section className={panel}>
            <h2 className="text-base font-semibold text-on-surface">{detail.data.name} · 质量指标</h2>
          </section>
          <section className={panel}>
            <QualityChecks checks={metrics.quality.checks} />
          </section>
          <section className={panel}>
            <h3 className="text-sm font-medium">缺失率 Top</h3>
            <div className="space-y-2">
              {metrics.missing_rank.slice(0, 20).map((r) => (
                <div key={r.feature} className="flex items-center gap-2 text-sm">
                  <div className="w-36 truncate text-on-surface-variant">{r.label}</div>
                  <div className="h-2 flex-1 rounded bg-surface-container-high/40">
                    <div className="h-full rounded bg-zinc-400" style={{ width: `${Math.min(100, r.rate * 100)}%` }} />
                  </div>
                  <div className="w-14 text-right tabular-nums">{(r.rate * 100).toFixed(1)}%</div>
                </div>
              ))}
            </div>
          </section>
          <section className={panel}>
            <h3 className="text-sm font-medium">缺失矩阵</h3>
            <MissingMatrix
              grid={metrics.missing_matrix.grid}
              features={metrics.missing_matrix.features}
              note={metrics.missing_matrix.note}
            />
          </section>
          {metrics.safety && (
            <section className={panel}>
              <h3 className="text-sm font-medium">安全启发式</h3>
              <p className="text-sm text-on-surface-variant">
                疑似身份字段 {metrics.safety.identity_risk_count} · {metrics.safety.note}
              </p>
              <div className="mt-2 space-y-1 text-xs text-outline">
                {metrics.safety.identity_like_fields?.slice(0, 12).map((f) => (
                  <div key={f.field_id}>{f.label}</div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </WorkspaceLayout>
  )
}

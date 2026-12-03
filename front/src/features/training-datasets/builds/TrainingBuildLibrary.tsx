import { useState } from "react"
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { useNavigate } from "react-router-dom"
import { apiClient } from "@/api/client"
import { env } from "@/config/env"
import { CatalogViewToggle, type CatalogView } from "@/components/catalog/CatalogViewToggle"

type BuildSummary = {
  id: string
  name: string
  mode: string
  status: string
  package_bytes: number
  created_at?: string | null
  summary: Record<string, unknown>
  error_message?: string | null
}

const control = "rounded-md border border-outline-variant/60 bg-surface-container-lowest px-3 py-2 text-sm"
const cardShell = "rounded-md border border-outline-variant/40 bg-surface-container-lowest p-3 space-y-3"

function formatBytes(n: number) {
  if (n < 1024) return `${n} B`
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`
  return `${(n / (1024 * 1024)).toFixed(1)} MB`
}

function formatTime(iso?: string | null) {
  return iso?.replace("T", " ").slice(0, 19) || "—"
}

export function TrainingBuildLibrary({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
  focusBuildId?: string | null
}) {
  const base = `/projects/${encodeURIComponent(projectId)}/datasets/${encodeURIComponent(datasetId)}/training/builds`
  const client = useQueryClient()
  const navigate = useNavigate()
  const [view, setView] = useState<CatalogView>("card")

  const list = useQuery({
    queryKey: [base],
    queryFn: async () => (await apiClient.get<{ items: BuildSummary[] }>(base)).data.items,
  })

  const download = useMutation({
    mutationFn: async (item: BuildSummary) => {
      const res = await apiClient.get(`${base}/${encodeURIComponent(item.id)}/download`, {
        responseType: "blob",
        timeout: env.uploadTimeout,
      })
      const url = URL.createObjectURL(res.data)
      const a = document.createElement("a")
      a.href = url
      a.download = `${item.name}.zip`
      a.click()
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    },
  })

  const remove = useMutation({
    mutationFn: async (buildId: string) => {
      await apiClient.delete(`${base}/${encodeURIComponent(buildId)}`)
    },
    onSuccess: () => {
      void client.invalidateQueries({ queryKey: [base] })
    },
  })

  const items = list.data ?? []

  const actions = (item: BuildSummary) => (
    <div className="flex flex-wrap gap-1.5">
      <button type="button" className={control} onClick={() => navigate(`/training-builds/${encodeURIComponent(item.id)}`)}>
        看详情
      </button>
      <button type="button" className={control} onClick={() => navigate(`/training-builds/${encodeURIComponent(item.id)}/quality`)}>
        质量指标
      </button>
      <button type="button" className={control} disabled={download.isPending} onClick={() => download.mutate(item)}>
        下载
      </button>
      <button
        type="button"
        className={`${control} text-error`}
        disabled={remove.isPending}
        onClick={() => {
          if (window.confirm(`确认删除训练集「${item.name}」？此操作不可恢复。`)) remove.mutate(item.id)
        }}
      >
        删除
      </button>
    </div>
  )

  return (
    <div className="w-full space-y-4 px-1">
      <section className={cardShell}>
        <div className="flex flex-wrap items-center gap-3">
          <div className="min-w-0 flex-1">
            <p className="text-xs uppercase tracking-wide text-outline">Training Builds</p>
            <h2 className="text-lg font-semibold text-on-surface">训练列表</h2>
            <p className="mt-1 text-sm text-on-surface-variant">卡片 / 列表切换；详情与质量指标各自打开独立页面。</p>
          </div>
          <CatalogViewToggle value={view} onChange={setView} />
          <button type="button" className={control} onClick={() => void client.invalidateQueries({ queryKey: [base] })}>
            刷新
          </button>
        </div>
      </section>

      {list.isPending && <p className="text-sm text-on-surface-variant">读取构建记录…</p>}
      {list.isError && <p role="alert" className="text-sm text-error">{list.error.message}</p>}
      {!list.isPending && items.length === 0 && (
        <div className="rounded-md border border-dashed border-outline-variant/50 px-4 py-10 text-center text-sm text-on-surface-variant">
          尚无构建。请先在「训练数据集」工厂中构建。
        </div>
      )}

      {view === "card" && items.length > 0 && (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {items.map((item) => (
            <article key={item.id} className="flex flex-col gap-3 rounded-md border border-outline-variant/40 bg-surface-container-lowest p-4">
              <div className="min-w-0">
                <div className="truncate font-medium text-on-surface" title={item.name}>{item.name}</div>
                <div className="mt-1 text-[11px] text-outline">
                  {item.mode} · {item.status} · {formatBytes(item.package_bytes || 0)}
                </div>
                <div className="mt-1 text-[11px] text-on-surface-variant">
                  {formatTime(item.created_at)} · 样本 {String(item.summary?.valid_samples ?? "—")} · 特征 {String(item.summary?.feature_count ?? "—")}
                </div>
              </div>
              <div className="mt-auto">{actions(item)}</div>
            </article>
          ))}
        </div>
      )}

      {view === "list" && items.length > 0 && (
        <div className="overflow-auto rounded-md border border-outline-variant/40">
          <table className="w-full min-w-[720px] text-left text-sm">
            <thead className="bg-surface-container-low text-xs text-outline">
              <tr>
                <th className="px-3 py-2 font-medium">名称</th>
                <th className="px-3 py-2 font-medium">模式</th>
                <th className="px-3 py-2 font-medium">样本</th>
                <th className="px-3 py-2 font-medium">特征</th>
                <th className="px-3 py-2 font-medium">大小</th>
                <th className="px-3 py-2 font-medium">时间</th>
                <th className="px-3 py-2 font-medium">操作</th>
              </tr>
            </thead>
            <tbody>
              {items.map((item) => (
                <tr key={item.id} className="border-t border-outline-variant/30">
                  <td className="px-3 py-2 font-medium text-on-surface">{item.name}</td>
                  <td className="px-3 py-2 text-on-surface-variant">{item.mode}</td>
                  <td className="px-3 py-2 tabular-nums">{String(item.summary?.valid_samples ?? "—")}</td>
                  <td className="px-3 py-2 tabular-nums">{String(item.summary?.feature_count ?? "—")}</td>
                  <td className="px-3 py-2 tabular-nums">{formatBytes(item.package_bytes || 0)}</td>
                  <td className="px-3 py-2 text-on-surface-variant">{formatTime(item.created_at)}</td>
                  <td className="px-3 py-2">{actions(item)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {(download.isError || remove.isError) && (
        <p role="alert" className="text-sm text-error">
          {download.isError ? `下载失败：${download.error.message}` : `删除失败：${remove.error.message}`}
        </p>
      )}
    </div>
  )
}

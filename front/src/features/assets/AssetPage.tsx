import { Link, useLocation, useNavigate } from "react-router-dom"
import { useEffect, useMemo, useState } from "react"
import { useMutation, useQuery } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import {
  formatRows,
  formatTime,
  shortId,
  type AssetSummary,
} from "@/components/asset-detail"

type JobRow = { id: string; status: string }

function AssetList({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
}) {
  const navigate = useNavigate()
  const location = useLocation()
  const handoffJobId =
    (location.state as { jobId?: string } | null)?.jobId ?? ""

  const base =
    "/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId) +
    "/gir-v2"

  const assets = useQuery({
    queryKey: ["assets-v2", base],
    queryFn: async () =>
      (await apiClient.get<AssetSummary[]>(base + "/assets")).data,
  })
  const jobs = useQuery({
    queryKey: ["asset-jobs", base],
    queryFn: async () =>
      (await apiClient.get<JobRow[]>(base + "/jobs")).data,
  })

  const eligible = useMemo(() => {
    const registered = new Set((assets.data ?? []).map((a) => a.job_id))
    return (jobs.data ?? []).filter(
      (j) => j.status === "validated" && !registered.has(j.id),
    )
  }, [assets.data, jobs.data])

  const [jobId, setJobId] = useState(handoffJobId)
  const [name, setName] = useState(
    handoffJobId ? `治理产物-${shortId(handoffJobId)}` : "",
  )

  useEffect(() => {
    if (!handoffJobId) return
    setJobId(handoffJobId)
    setName((prev) =>
      prev.trim() ? prev : `治理产物-${shortId(handoffJobId)}`,
    )
  }, [handoffJobId])

  const activeJob =
    eligible.find((j) => j.id === jobId)?.id ??
    eligible.find((j) => j.id === handoffJobId)?.id ??
    eligible[0]?.id ??
    ""

  const publish = useMutation({
    mutationFn: async () =>
      (
        await apiClient.post<AssetSummary>(
          base + "/jobs/" + encodeURIComponent(activeJob) + "/publish",
          { name: name.trim() },
        )
      ).data,
    onSuccess: (asset) => {
      setJobId("")
      setName("")
      void assets.refetch()
      navigate(`/exports/${asset.id}`)
    },
  })

  const canRegister = eligible.length > 0

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-lg font-medium">数据资产</h1>
          <p className="text-sm text-muted-foreground">
            资产列表。点进去查看详情。
          </p>
        </div>
        <Button asChild variant="outline" size="sm">
          <Link to="/gir-v2">← 治理生产</Link>
        </Button>
      </div>

      {(assets.isError || jobs.isError) && (
        <ErrorState
          error={assets.error ?? jobs.error}
          onRetry={() => {
            void assets.refetch()
            void jobs.refetch()
          }}
        />
      )}

      {canRegister && (
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="治理任务"
            className="min-w-[180px] rounded border bg-background px-3 py-2 text-sm"
            value={activeJob}
            disabled={publish.isPending}
            onChange={(e) => {
              const id = e.target.value
              setJobId(id)
              if (id && !name.trim()) setName(`治理产物-${shortId(id)}`)
            }}
          >
            {eligible.map((j) => (
              <option key={j.id} value={j.id}>
                {j.id === handoffJobId ? "刚完成" : "可注册"} · {shortId(j.id)}
              </option>
            ))}
          </select>
          <input
            aria-label="资产名称"
            className="min-w-[160px] flex-1 rounded border bg-background px-3 py-2 text-sm"
            placeholder="资产名称"
            maxLength={200}
            value={name}
            disabled={publish.isPending}
            onChange={(e) => setName(e.target.value)}
          />
          <Button
            disabled={!activeJob || !name.trim() || publish.isPending}
            onClick={() => publish.mutate()}
          >
            {publish.isPending ? "注册中…" : "注册"}
          </Button>
        </div>
      )}

      {!canRegister && assets.data && jobs.data && (
        <p className="text-sm text-muted-foreground">
          暂无待注册产物。
          <Link className="ml-1 underline" to="/gir-v2">
            去治理
          </Link>
        </p>
      )}

      {publish.isError && (
        <p role="alert" className="text-sm text-destructive">
          {publish.error.message}
        </p>
      )}

      {assets.isPending && (
        <p className="text-sm text-muted-foreground">加载中…</p>
      )}

      {!assets.isPending && assets.data?.length === 0 && (
        <p className="text-sm text-muted-foreground">还没有资产</p>
      )}

      {!!assets.data?.length && (
        <div className="overflow-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="text-xs text-muted-foreground">
                <th className="py-2 pr-3 font-normal">名称</th>
                <th className="py-2 pr-3 font-normal">行数</th>
                <th className="py-2 pr-3 font-normal">字段</th>
                <th className="py-2 pr-3 font-normal">任务</th>
                <th className="py-2 font-normal">时间</th>
              </tr>
            </thead>
            <tbody>
              {assets.data.map((a) => (
                <tr
                  key={a.id}
                  className="cursor-pointer border-t hover:bg-muted/40"
                  onClick={() => navigate(`/exports/${a.id}`)}
                >
                  <td className="py-2.5 pr-3 font-medium">{a.name}</td>
                  <td className="py-2.5 pr-3 tabular-nums">
                    {formatRows(a.manifest.rows)}
                  </td>
                  <td className="py-2.5 pr-3 tabular-nums">
                    {a.manifest.schema.length}
                  </td>
                  <td className="py-2.5 pr-3 font-mono text-xs">
                    {shortId(a.job_id)}
                  </td>
                  <td className="py-2.5 text-xs text-muted-foreground">
                    {formatTime(a.created_at)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

export function AssetPage() {
  return (
    <WorkspaceLayout hideHeading title="数据资产">
      <DatasetSelector>
        {(projectId, datasetId) => (
          <AssetList
            key={projectId + ":" + datasetId}
            projectId={projectId}
            datasetId={datasetId}
          />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

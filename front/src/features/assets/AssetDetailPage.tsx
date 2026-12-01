import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import {
  AssetDetail,
  AssetLineageSummary,
  type AssetLineage,
  type AssetSummary,
} from "@/components/asset-detail"
import { downloadArtifact } from "@/features/governance/downloadArtifact"

type AssetDetailPayload = {
  asset: AssetSummary
  quality: {
    total_rows: number
    passed_rows: number
    rejected_rows: number
    pass_ratio: number | null
  }
  lineage: AssetLineage
  integrity: string
}

function DetailBody({
  projectId,
  datasetId,
  assetId,
}: {
  projectId: string
  datasetId: string
  assetId: string
}) {
  const base =
    "/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId) +
    "/gir-v2"

  const detailQ = useQuery({
    queryKey: ["asset-detail-v2", base, assetId],
    queryFn: async () =>
      (
        await apiClient.get<AssetDetailPayload>(
          base + "/assets/" + encodeURIComponent(assetId) + "/detail",
        )
      ).data,
  })

  const download = useMutation({
    mutationFn: async () =>
      downloadArtifact(
        base + "/assets/" + encodeURIComponent(assetId) + "/download",
        `asset-${assetId.slice(0, 8)}.csv`,
      ),
  })

  if (detailQ.isError) {
    return (
      <ErrorState
        error={detailQ.error}
        onRetry={() => void detailQ.refetch()}
      />
    )
  }

  if (detailQ.isPending) {
    return <p className="text-sm text-muted-foreground">加载中…</p>
  }

  const { asset, quality, lineage, integrity } = detailQ.data

  return (
    <div className="space-y-4">
      <Button asChild variant="outline" size="sm">
        <Link to="/exports">← 资产列表</Link>
      </Button>

      <AssetDetail
        asset={asset}
        actions={
          <>
            <Button asChild variant="outline">
              <Link to="/gir-v2">查看治理</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/lineage" state={{ jobId: asset.job_id }}>
                数据血缘
              </Link>
            </Button>
            <Button
              variant="outline"
              disabled={download.isPending}
              onClick={() => download.mutate()}
            >
              {download.isPending ? "下载中…" : "下载 CSV"}
            </Button>
          </>
        }
        footer={
          <div className="space-y-4">
            <section className="grid gap-2 sm:grid-cols-3">
              {[
                ["合格行", quality.passed_rows],
                ["隔离行", quality.rejected_rows],
                [
                  "通过率",
                  quality.pass_ratio == null
                    ? "—"
                    : (quality.pass_ratio * 100).toFixed(2) + "%",
                ],
              ].map(([k, v]) => (
                <div key={String(k)} className="rounded border px-3 py-2">
                  <p className="text-xs text-muted-foreground">{k}</p>
                  <p className="text-lg tabular-nums">{v}</p>
                </div>
              ))}
            </section>
            <AssetLineageSummary
              lineage={lineage}
              jobId={asset.job_id}
              integrity={integrity}
            />
          </div>
        }
      />

      {download.isError && (
        <p role="alert" className="text-sm text-destructive">
          {download.error.message}
        </p>
      )}
    </div>
  )
}

export function AssetDetailPage() {
  const { assetId = "" } = useParams()

  return (
    <WorkspaceLayout hideHeading title="资产详情">
      <DatasetSelector>
        {(projectId, datasetId) => (
          <DetailBody
            key={`${projectId}:${datasetId}:${assetId}`}
            projectId={projectId}
            datasetId={datasetId}
            assetId={assetId}
          />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

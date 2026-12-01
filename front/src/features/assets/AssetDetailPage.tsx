import { Link, useParams } from "react-router-dom"
import { useMutation, useQuery } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import {
  AssetDetail,
  type AssetSummary,
} from "@/components/asset-detail"
import { downloadArtifact } from "@/features/governance/downloadArtifact"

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

  const assetQ = useQuery({
    queryKey: ["assets-v2", base],
    queryFn: async () =>
      (await apiClient.get<AssetSummary[]>(base + "/assets")).data,
  })

  const asset = assetQ.data?.find((a) => a.id === assetId) ?? null

  const download = useMutation({
    mutationFn: async () =>
      downloadArtifact(
        base + "/assets/" + encodeURIComponent(assetId) + "/download",
        `asset-${assetId.slice(0, 8)}.parquet`,
      ),
  })

  if (assetQ.isError) {
    return (
      <ErrorState
        error={assetQ.error}
        onRetry={() => void assetQ.refetch()}
      />
    )
  }

  if (assetQ.isPending) {
    return <p className="text-sm text-muted-foreground">加载中…</p>
  }

  if (!asset) {
    return (
      <div className="space-y-3">
        <p className="text-sm text-muted-foreground">资产不存在或已删除。</p>
        <Button asChild variant="outline">
          <Link to="/exports">返回资产列表</Link>
        </Button>
      </div>
    )
  }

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
            <Button
              variant="outline"
              disabled={download.isPending}
              onClick={() => download.mutate()}
            >
              {download.isPending ? "下载中…" : "下载 Parquet"}
            </Button>
          </>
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

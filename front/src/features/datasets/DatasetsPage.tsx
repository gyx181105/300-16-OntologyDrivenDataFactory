import { useEffect, useState, type FormEvent } from "react"
import { Link } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { useProjects } from "@/hooks/use-projects"
import {
  useDatasets,
  useDeleteDataset,
  useUploadDataset,
} from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { EmptyState } from "@/components/common/EmptyState"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog"
import { apiClient } from "@/api/client"

const PREVIEW_PAGE = 20

function formatUploadTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString("zh-CN")
}

type RowsPreview = {
  label: string
  columns: string[]
  rows: Record<string, string | number | boolean | null>[]
  offset: number
  total: number
}

function formatCell(value: string | number | boolean | null) {
  if (value === null) return "∅"
  if (typeof value === "boolean") return value ? "true" : "false"
  return String(value)
}

function DatasetRowsPreviewDialog({
  open,
  onOpenChange,
  projectId,
  datasetId,
  datasetName,
}: {
  open: boolean
  onOpenChange: (open: boolean) => void
  projectId: string
  datasetId: string
  datasetName: string
}) {
  const [offset, setOffset] = useState(0)

  useEffect(() => {
    if (open) setOffset(0)
  }, [open, datasetId])

  const base =
    "/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId)

  const q = useQuery({
    queryKey: ["dataset-rows-preview", projectId, datasetId, offset],
    enabled: open && !!datasetId,
    queryFn: async () =>
      (
        await apiClient.get<RowsPreview>(base + "/rows-preview", {
          params: { offset, limit: PREVIEW_PAGE },
        })
      ).data,
  })

  const total = q.data?.total ?? 0
  const end = Math.min(total, offset + (q.data?.rows.length ?? 0))
  const canPrev = offset > 0
  const canNext = end < total

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="flex max-h-[85vh] w-[min(96vw,72rem)] max-w-none flex-col gap-3 sm:max-w-none">
        <DialogHeader>
          <DialogTitle>{q.data?.label ?? datasetName}</DialogTitle>
          <DialogDescription>
            数据集样本预览
            {q.data
              ? ` · 共 ${q.data.total.toLocaleString("zh-CN")} 行`
              : ""}
          </DialogDescription>
        </DialogHeader>

        {q.isError && (
          <ErrorState error={q.error} onRetry={() => void q.refetch()} />
        )}
        {q.isPending && (
          <p className="text-sm text-muted-foreground">加载预览…</p>
        )}
        {q.data && (
          <>
            <div className="min-h-0 flex-1 overflow-auto rounded border">
              {q.data.rows.length === 0 ? (
                <p className="p-4 text-sm text-muted-foreground">暂无记录</p>
              ) : (
                <table className="w-max min-w-full text-left text-xs">
                  <thead className="sticky top-0 bg-background">
                    <tr>
                      <th className="border-b px-2 py-1.5 text-muted-foreground">
                        #
                      </th>
                      {q.data.columns.map((col) => (
                        <th
                          key={col}
                          className="border-b px-2 py-1.5 font-medium whitespace-nowrap"
                        >
                          {col}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {q.data.rows.map((row, i) => (
                      <tr key={offset + i} className="border-t">
                        <td className="px-2 py-1.5 tabular-nums text-muted-foreground">
                          {offset + i + 1}
                        </td>
                        {q.data.columns.map((col) => (
                          <td
                            key={col}
                            className="max-w-[14rem] truncate px-2 py-1.5 whitespace-nowrap"
                            title={formatCell(row[col] ?? null)}
                          >
                            {formatCell(row[col] ?? null)}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="text-xs text-muted-foreground">
                {total === 0
                  ? "0 行"
                  : `第 ${offset + 1}–${end} 行 / ${total.toLocaleString("zh-CN")}`}
              </p>
              <div className="flex gap-2">
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!canPrev || q.isFetching}
                  onClick={() =>
                    setOffset((o) => Math.max(0, o - PREVIEW_PAGE))
                  }
                >
                  上一页
                </Button>
                <Button
                  variant="outline"
                  size="sm"
                  disabled={!canNext || q.isFetching}
                  onClick={() => setOffset((o) => o + PREVIEW_PAGE)}
                >
                  下一页
                </Button>
              </div>
            </div>
          </>
        )}
      </DialogContent>
    </Dialog>
  )
}

function ProjectDatasets({ projectId }: { projectId: string }) {
  const query = useDatasets(projectId)
  const upload = useUploadDataset()
  const remove = useDeleteDataset()
  const selectDataset = useWorkspaceStore((s) => s.selectDataset)
  const activeDataset = useWorkspaceStore((s) => s.datasetId)
  const [name, setName] = useState("")
  const [file, setFile] = useState<File | null>(null)
  const [inputKey, setInputKey] = useState(0)
  const [preview, setPreview] = useState<{ id: string; name: string } | null>(
    null,
  )

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!file || !name.trim() || upload.isPending) return
    try {
      const created = await upload.mutateAsync({
        projectId,
        name: name.trim(),
        file,
      })
      selectDataset(projectId, created.id)
      setName("")
      setFile(null)
      setInputKey((k) => k + 1)
    } catch {
      /* mutation state renders the error */
    }
  }

  async function onDelete(datasetId: string, datasetName: string) {
    if (remove.isPending) return
    if (!window.confirm(`删除数据集「${datasetName}」？删除后列表中不再显示。`))
      return
    try {
      await remove.mutateAsync({ projectId, datasetId })
      if (activeDataset === datasetId) selectDataset(projectId, "")
      if (preview?.id === datasetId) setPreview(null)
    } catch {
      /* mutation state renders the error */
    }
  }

  return (
    <div className="space-y-4">
      <form onSubmit={submit} className="space-y-3 rounded-md border p-4">
        <h2 className="font-medium">导入 CSV 数据集</h2>
        <p className="text-xs text-muted-foreground">
          仅限 CSV。研发环境请使用合成或脱敏数据。
        </p>
        <div className="grid gap-3 sm:grid-cols-2">
          <div className="space-y-2">
            <Label htmlFor="dataset-name">数据集名称</Label>
            <Input
              id="dataset-name"
              required
              maxLength={200}
              value={name}
              disabled={upload.isPending}
              onChange={(e) => setName(e.target.value)}
            />
          </div>
          <div className="space-y-2">
            <Label htmlFor="dataset-file">CSV 文件</Label>
            <Input
              key={inputKey}
              id="dataset-file"
              type="file"
              accept=".csv,text/csv"
              required
              disabled={upload.isPending}
              onChange={(e) => setFile(e.target.files?.[0] ?? null)}
            />
          </div>
        </div>
        <Button
          type="submit"
          disabled={!file || !name.trim() || upload.isPending}
        >
          {upload.isPending ? "导入中…" : "导入数据集"}
        </Button>
        {upload.isError && <ErrorState error={upload.error} />}
        {remove.isError && <ErrorState error={remove.error} />}
        {upload.isSuccess && (
          <p role="status" className="text-sm text-success">
            导入成功。
            <Link to="/profiling" className="underline">
              开始数据画像 →
            </Link>
          </p>
        )}
      </form>
      {query.isPending ? (
        <LoadingState />
      ) : query.isError ? (
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      ) : !query.data?.length ? (
        <EmptyState
          title="暂无数据集"
          description="上传 CSV 开始建立数据资产。"
        />
      ) : (
        <div className="overflow-x-auto rounded-md border">
          <table className="odge-table w-full text-left text-sm">
            <thead>
              <tr>
                <th className="p-3">数据集名称</th>
                <th className="p-3">行数</th>
                <th className="p-3">字段数</th>
                <th className="p-3">上传时间</th>
                <th className="p-3 text-right">操作</th>
              </tr>
            </thead>
            <tbody>
              {query.data.map((d) => (
                <tr key={d.id} className="border-t">
                  <td className="p-3">
                    <button
                      type="button"
                      className="font-medium underline underline-offset-4 hover:text-foreground"
                      onClick={() => setPreview({ id: d.id, name: d.name })}
                      title="预览数据"
                    >
                      {d.name}
                    </button>
                  </td>
                  <td className="p-3 tabular-nums">
                    {d.row_count.toLocaleString()}
                  </td>
                  <td className="p-3 tabular-nums">
                    {d.field_count.toLocaleString()}
                  </td>
                  <td className="p-3 whitespace-nowrap text-muted-foreground">
                    {formatUploadTime(d.created_at)}
                  </td>
                  <td className="p-3 text-right">
                    <div className="inline-flex flex-wrap items-center justify-end gap-3">
                      <Link
                        to="/profiling"
                        onClick={() => selectDataset(projectId, d.id)}
                        className="font-medium underline underline-offset-4"
                      >
                        {activeDataset === d.id ? "继续分析" : "选择并分析"}
                      </Link>
                      <button
                        type="button"
                        className="font-medium text-destructive underline underline-offset-4 disabled:opacity-50"
                        disabled={remove.isPending}
                        onClick={() => void onDelete(d.id, d.name)}
                      >
                        删除
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <DatasetRowsPreviewDialog
        open={!!preview}
        onOpenChange={(open) => {
          if (!open) setPreview(null)
        }}
        projectId={projectId}
        datasetId={preview?.id ?? ""}
        datasetName={preview?.name ?? ""}
      />
    </div>
  )
}

export function DatasetsPage() {
  const projects = useProjects()
  const selected = useWorkspaceStore((s) => s.projectId)
  const projectId = projects.data?.some((p) => p.id === selected)
    ? selected
    : ""
  return (
    <WorkspaceLayout
      hideHeading
      title="导入数据"
      description="上传 CSV 后自动选择新数据集，也可从列表选择已有数据集。"
    >
      {projects.isPending ? (
        <LoadingState />
      ) : projects.isError ? (
        <ErrorState
          error={projects.error}
          onRetry={() => void projects.refetch()}
        />
      ) : !projectId ? (
        <EmptyState
          title="请选择项目"
          action={
            <Link to="/projects" className="underline">
              前往项目管理
            </Link>
          }
        />
      ) : (
        <ProjectDatasets key={projectId} projectId={projectId} />
      )}
    </WorkspaceLayout>
  )
}

import { useState } from "react"
import type { ColumnDef } from "@tanstack/react-table"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { FieldProfilePanel } from "./FieldProfilePanel"
import { DataTable } from "@/components/data-table/DataTable"
import { useProfiling } from "@/hooks/use-profiling"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import type { FieldProfile } from "@/types/metadata"
const columns: ColumnDef<FieldProfile>[] = [{ accessorKey: "name", header: "字段名称" }, { accessorKey: "inferred_type", header: "推断类型" }, { id: "missing", accessorFn: r => r.statistics.null_ratio, header: "缺失率", cell: c => c.row.original.statistics.sample_count ? (c.row.original.statistics.null_ratio * 100).toFixed(1) + "%" : "—" }]
function Profiles({ projectId, datasetId }: { projectId: string; datasetId: string }) {
  const query = useProfiling(projectId, datasetId)
  const [selected, setSelected] = useState<number | null>(null)
  if (query.isPending) return <LoadingState label="计算数据画像" />
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />
  return <div className="space-y-3"><p className="text-sm text-muted-foreground">样本行数：{query.data.sampled_rows.toLocaleString()} · {query.data.truncated ? "确定性前缀采样（非全量）" : "全量行统计"}</p><div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_280px]"><DataTable data={query.data.fields} columns={columns} getRowId={r => String(r.ordinal)} onSelect={r => setSelected(r.ordinal)} /><aside className="rounded border p-4"><FieldProfilePanel field={query.data.fields.find(r => r.ordinal === selected) ?? null} /></aside></div></div>
}
export function ProfilingPage() { return <WorkspaceLayout hideHeading title="数据画像" description="字段类型推断与样本质量统计"><DatasetSelector>{(projectId,datasetId) => <Profiles key={datasetId} projectId={projectId} datasetId={datasetId} />}</DatasetSelector></WorkspaceLayout> }

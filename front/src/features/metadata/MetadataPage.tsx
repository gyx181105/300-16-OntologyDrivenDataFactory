import { useState } from "react"
import type { ColumnDef } from "@tanstack/react-table"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "./DatasetSelector"
import { FieldInspector } from "./FieldInspector"
import { DataTable } from "@/components/data-table/DataTable"
import { useMetadata } from "@/hooks/use-metadata"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import type { FieldMetadata } from "@/types/metadata"
const columns: ColumnDef<FieldMetadata>[] = [{ accessorKey: "physical_name", header: "字段名称" }, { accessorKey: "ordinal", header: "序号", cell: c => c.row.original.ordinal + 1 }, { accessorKey: "physical_type", header: "物理类型" }]
function Fields({ projectId, datasetId }: { projectId: string; datasetId: string }) {
  const query = useMetadata(projectId, datasetId)
  const [selected, setSelected] = useState<string>("")
  if (query.isPending) return <LoadingState />
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />
  return <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_280px]"><DataTable data={query.data} columns={columns} getRowId={r => r.id} onSelect={r => setSelected(r.id)} /><aside className="rounded border p-4"><FieldInspector field={query.data.find(r => r.id === selected) ?? null} /></aside></div>
}
export function MetadataPage() { return <WorkspaceLayout title="元数据" description="物理字段目录与属性"><DatasetSelector>{(projectId,datasetId) => <Fields key={datasetId} projectId={projectId} datasetId={datasetId} />}</DatasetSelector></WorkspaceLayout> }

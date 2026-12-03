import { TableOntologyPanel } from "./TableOntologyPanel"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"

export function CognitivePage() {
  return (
    <WorkspaceLayout
      hideHeading
      title="识别与审核"
      description="整表 LLM 生成本体草案，在字段映射中一并审核时间语义"
    >
      <DatasetSelector>
        {(projectId, datasetId) => (
          <TableOntologyPanel
            key={projectId + ":" + datasetId}
            projectId={projectId}
            datasetId={datasetId}
          />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

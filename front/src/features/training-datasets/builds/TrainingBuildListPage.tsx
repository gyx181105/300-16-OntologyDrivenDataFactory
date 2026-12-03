import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { WorkspaceScopeSelects } from "@/components/common/WorkspaceScopeSelects"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { TrainingBuildLibrary } from "./TrainingBuildLibrary"

export function TrainingBuildListPage() {
  return (
    <WorkspaceLayout
      title="训练列表"
      description="已保存的训练集包、指标快照与下载"
      toolbar={<WorkspaceScopeSelects />}
    >
      <DatasetSelector>
        {(projectId, datasetId) => (
          <TrainingBuildLibrary key={`${projectId}:${datasetId}`} projectId={projectId} datasetId={datasetId} />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

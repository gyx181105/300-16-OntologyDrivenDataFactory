import { apiClient } from "@/api/client"
import { datasetPath } from "@/api/metadata"
import type { FieldContextGraph } from "@/types/semantic"

export async function getContextGraph(
  projectId: string,
  datasetId: string,
  signal?: AbortSignal,
) {
  return (
    await apiClient.get<FieldContextGraph>(
      datasetPath(projectId, datasetId) + "/context-graph",
      { signal, timeout: 120000 },
    )
  ).data
}

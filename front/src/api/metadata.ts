import { apiClient } from "@/api/client"
import type { FieldMetadata } from "@/types/metadata"
export const datasetPath = (projectId: string, datasetId: string) => "/projects/" + encodeURIComponent(projectId) + "/datasets/" + encodeURIComponent(datasetId)
export async function getMetadata(projectId: string, datasetId: string, signal?: AbortSignal) {
  return (await apiClient.get<FieldMetadata[]>(datasetPath(projectId, datasetId) + "/fields", { signal })).data
}

import { apiClient } from "@/api/client"
import { datasetPath } from "./metadata"
import type { DatasetProfile } from "@/types/metadata"
export async function getProfile(projectId: string, datasetId: string, signal?: AbortSignal) {
  return (await apiClient.get<DatasetProfile>(datasetPath(projectId, datasetId) + "/profile", { signal, timeout: 120000 })).data
}

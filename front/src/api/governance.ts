import { apiClient } from "@/api/client"
import type { GovernanceJob } from "@/types/api"
export async function getGovernanceJob(jobId: string, signal?: AbortSignal): Promise<GovernanceJob> {
  return (await apiClient.get<GovernanceJob>("/jobs/" + encodeURIComponent(jobId), { signal })).data
}

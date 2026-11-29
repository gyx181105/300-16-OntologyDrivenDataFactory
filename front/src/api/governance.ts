import { apiClient } from "@/api/client"
import type { GovernanceJob } from "@/types/api"
export async function getGovernanceJob(jobId: string, signal?: AbortSignal): Promise<GovernanceJob> {
  return (await apiClient.get<GovernanceJob>("/jobs/" + encodeURIComponent(jobId), { signal })).data
}

import { datasetPath } from "@/api/metadata"
import type { Policies, PlanPreview } from "@/types/gir"
export async function previewGovernancePlan(projectId:string,datasetId:string,policies:Policies){
 return (await apiClient.post<PlanPreview>(datasetPath(projectId,datasetId)+"/governance-preview",{policies},{timeout:120000})).data
}

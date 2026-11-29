import { useMutation } from "@tanstack/react-query"
import { previewGovernancePlan } from "@/api/governance"
import type { Policies } from "@/types/gir"
export function useGovernancePreview(projectId:string,datasetId:string){
 return useMutation({mutationFn:(policies:Policies)=>previewGovernancePlan(projectId,datasetId,policies),retry:false})
}

import {useQuery} from "@tanstack/react-query"
import {apiClient} from "@/api/client"
export type ProductionProgress={total_fields:number;reviewed:Record<string,string>;mapped:number;next_offset:number|null;latest_job:{id:string;status:string}|null;asset_count:number;latest_job_registered:boolean}
export function useProductionProgress(projectId:string,datasetId:string){
 return useQuery({queryKey:["production-progress",projectId,datasetId],enabled:!!projectId&&!!datasetId,staleTime:0,refetchOnMount:"always",queryFn:async()=>(await apiClient.get<ProductionProgress>("/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/production-progress")).data})
}

import { useQuery } from "@tanstack/react-query"
import { getOntology,getAlignment } from "@/api/ontology"
export function useOntology(projectId:string,datasetId:string){
 return useQuery({queryKey:["ontology",projectId,datasetId],queryFn:({signal})=>getOntology(projectId,datasetId,signal),enabled:!!projectId&&!!datasetId,retry:false})
}
export function useAlignment(projectId:string,datasetId:string){
 return useQuery({queryKey:["alignment",projectId,datasetId],queryFn:({signal})=>getAlignment(projectId,datasetId,signal),enabled:false,retry:false})
}

import { useQuery } from "@tanstack/react-query"
import { getSemantics, getContextGraph } from "@/api/semantic"
export function useSemantics(projectId: string, datasetId: string) {
  return useQuery({queryKey:["semantics",projectId,datasetId],queryFn:({signal})=>getSemantics(projectId,datasetId,signal),enabled:!!projectId&&!!datasetId,staleTime:Infinity,retry:false})
}
export function useContextGraph(projectId: string, datasetId: string) {
  return useQuery({queryKey:["context-graph",projectId,datasetId],queryFn:({signal})=>getContextGraph(projectId,datasetId,signal),enabled:!!projectId&&!!datasetId,staleTime:Infinity,retry:false})
}

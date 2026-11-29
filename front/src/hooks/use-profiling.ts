import { useQuery } from "@tanstack/react-query"
import { getProfile } from "@/api/profiling"
export function useProfiling(projectId: string, datasetId: string) {
  return useQuery({ queryKey: ["profiling", projectId, datasetId], queryFn: ({ signal }) => getProfile(projectId, datasetId, signal), enabled: !!projectId && !!datasetId, staleTime: Infinity, retry: false })
}

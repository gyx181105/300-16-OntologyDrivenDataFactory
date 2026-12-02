import { useQuery } from "@tanstack/react-query"
import { getContextGraph } from "@/api/semantic"

export function useContextGraph(projectId: string, datasetId: string) {
  return useQuery({
    queryKey: ["context-graph", projectId, datasetId],
    queryFn: ({ signal }) => getContextGraph(projectId, datasetId, signal),
    enabled: !!projectId && !!datasetId,
    staleTime: Infinity,
    retry: false,
  })
}

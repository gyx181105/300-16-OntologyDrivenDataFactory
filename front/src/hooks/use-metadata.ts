import { useQuery } from "@tanstack/react-query"
import { getMetadata } from "@/api/metadata"
export function useMetadata(projectId: string, datasetId: string) {
  return useQuery({ queryKey: ["metadata", projectId, datasetId], queryFn: ({ signal }) => getMetadata(projectId, datasetId, signal), enabled: !!projectId && !!datasetId })
}

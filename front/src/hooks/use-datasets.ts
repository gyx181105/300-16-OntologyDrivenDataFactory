import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { listDatasets, uploadDataset } from "@/api/datasets"
import { queryKeys } from "@/api/query-keys"
export function useDatasets(projectId: string) {
  return useQuery({ queryKey: queryKeys.datasets.byProject(projectId), queryFn: ({ signal }) => listDatasets(projectId, signal), enabled: Boolean(projectId) })
}
export function useUploadDataset() {
  const client = useQueryClient()
  return useMutation({
    mutationFn: ({ projectId, name, file }: { projectId: string; name: string; file: File }) => uploadDataset(projectId, name, file),
    onSuccess: (_, input) => client.invalidateQueries({ queryKey: queryKeys.datasets.byProject(input.projectId) }),
  })
}

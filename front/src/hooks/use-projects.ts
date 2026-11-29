import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { createProject, listProjects } from "@/api/projects"
import { queryKeys } from "@/api/query-keys"
export function useProjects() {
  return useQuery({ queryKey: queryKeys.projects.all, queryFn: ({ signal }) => listProjects(signal) })
}
export function useCreateProject() {
  const client = useQueryClient()
  return useMutation({ mutationFn: createProject, onSuccess: () => client.invalidateQueries({ queryKey: queryKeys.projects.all }) })
}

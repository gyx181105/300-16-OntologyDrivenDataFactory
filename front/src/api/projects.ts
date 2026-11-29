import { apiClient } from "@/api/client"
import type { Project, ProjectInput } from "@/types/api"
export async function listProjects(signal?: AbortSignal): Promise<Project[]> {
  return (await apiClient.get<Project[]>("/projects", { signal })).data
}
export async function createProject(input: ProjectInput): Promise<Project> {
  return (await apiClient.post<Project>("/projects", input)).data
}

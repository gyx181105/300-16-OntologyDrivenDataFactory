import { apiClient } from "@/api/client"
import { ApiError } from "@/api/errors"
import { env } from "@/config/env"
import type { Dataset } from "@/types/api"
const path = (projectId: string) => "/projects/" + encodeURIComponent(projectId) + "/datasets"
export async function listDatasets(projectId: string, signal?: AbortSignal): Promise<Dataset[]> {
  return (await apiClient.get<Dataset[]>(path(projectId), { signal })).data
}
export async function uploadDataset(projectId: string, name: string, file: File, signal?: AbortSignal): Promise<Dataset> {
  if (file.size > 8 * 1024 ** 2 || !file.name.toLowerCase().endsWith(".csv")) throw new ApiError("请选择不超过 8 MiB 的 CSV 文件")
  const form = new FormData()
  form.append("name", name)
  form.append("file", file)
  return (await apiClient.post<Dataset>(path(projectId), form, { signal, timeout: env.uploadTimeout })).data
}

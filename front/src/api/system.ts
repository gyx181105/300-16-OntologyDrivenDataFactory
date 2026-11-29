import { apiClient, systemClient, unwrap } from "@/api/client"
import { ApiError } from "@/api/errors"
import type { ApiEnvelope, SystemInfo, SystemVersion } from "@/types/api"

export async function getSystemInfo(signal?: AbortSignal) {
  return unwrap((await apiClient.get<ApiEnvelope<SystemInfo>>("/system/info", { signal })).data)
}
export async function getSystemVersion(signal?: AbortSignal) {
  return unwrap((await apiClient.get<ApiEnvelope<SystemVersion>>("/system/version", { signal })).data)
}
export async function getHealth(signal?: AbortSignal) {
  const data = unwrap((await systemClient.get<ApiEnvelope<{ status: string; service: string; version: string }>>("/health", { signal })).data)
  if (data?.status !== "healthy") throw new ApiError("健康接口返回异常")
  return data
}

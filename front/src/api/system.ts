import { apiClient, systemClient, unwrap } from "@/api/client"
import { ApiError } from "@/api/errors"
import type { ApiEnvelope, SystemInfo, SystemVersion } from "@/types/api"
import type { ModelsPublicConfig, ModelsUpdatePayload } from "@/types/models"

export async function getSystemInfo(signal?: AbortSignal) {
  return unwrap((await apiClient.get<ApiEnvelope<SystemInfo>>("/system/info", { signal })).data)
}
export async function getSystemVersion(signal?: AbortSignal) {
  return unwrap((await apiClient.get<ApiEnvelope<SystemVersion>>("/system/version", { signal })).data)
}
export async function getSystemModels(signal?: AbortSignal) {
  return unwrap((await apiClient.get<ApiEnvelope<ModelsPublicConfig>>("/system/models", { signal })).data)
}

export async function updateSystemModels(payload: ModelsUpdatePayload, signal?: AbortSignal) {
  return unwrap(
    (
      await apiClient.put<ApiEnvelope<ModelsPublicConfig>>("/system/models", payload, {
        signal,
        timeout: 60_000,
      })
    ).data
  )
}

export type ModelProbeResult = {
  slot: string
  provider: string
  model: string
  ok: boolean
  latency_ms: number
  message: string
  error: string | null
}

export async function probeSystemModel(
  slot: string,
  draft?: { provider: string; model: string; base_url?: string; api_key?: string },
  signal?: AbortSignal,
) {
  return unwrap(
    (
      await apiClient.post<ApiEnvelope<ModelProbeResult>>(
        `/system/models/${encodeURIComponent(slot)}/probe`,
        draft
          ? {
              provider: draft.provider,
              model: draft.model,
              base_url: draft.base_url?.trim() ? draft.base_url.trim() : null,
              ...(draft.api_key?.trim() ? { api_key: draft.api_key.trim() } : {}),
            }
          : {},
        { signal, timeout: 60_000 }
      )
    ).data
  )
}
export async function getHealth(signal?: AbortSignal) {
  const data = unwrap((await systemClient.get<ApiEnvelope<{ status: string; service: string; version: string }>>("/health", { signal })).data)
  if (data?.status !== "healthy") throw new ApiError("健康接口返回异常")
  return data
}

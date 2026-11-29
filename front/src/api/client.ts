import axios from "axios"
import { env } from "@/config/env"
import { ApiError, normalizeApiError } from "@/api/errors"
import type { ApiEnvelope } from "@/types/api"

export const apiClient = axios.create({ baseURL: env.apiPrefix, timeout: env.requestTimeout, headers: { Accept: "application/json" } })
export const systemClient = axios.create({ timeout: env.requestTimeout, headers: { Accept: "application/json" } })
for (const client of [apiClient, systemClient]) {
  client.interceptors.response.use(response => response, error => Promise.reject(normalizeApiError(error)))
}
export function unwrap<T>(body: ApiEnvelope<T>): T {
  if (body?.success === true && body.error === null && body.data !== undefined) return body.data
  throw new ApiError("系统接口返回异常", undefined, body?.success === false ? body.error?.code : undefined, body?.request_id)
}

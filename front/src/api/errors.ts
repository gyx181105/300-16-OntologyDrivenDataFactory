import axios from "axios"

export class ApiError extends Error {
  readonly status?: number
  readonly code?: string
  readonly requestId?: string

  constructor(message: string, status?: number, code?: string, requestId?: string) {
    super(message)
    this.name = "ApiError"
    this.status = status
    this.code = code
    this.requestId = requestId
  }
}

export function normalizeApiError(error: unknown): Error {
  if (axios.isCancel(error)) return error
  if (error instanceof ApiError) return error
  if (!axios.isAxiosError(error)) return new ApiError("请求处理失败")
  const status = error.response?.status
  const body = error.response?.data
  const code = typeof body?.error?.code === "string" ? body.error.code : undefined
  const nestedMessage =
    typeof body?.error?.message === "string" ? body.error.message.trim() : ""
  const detail =
    typeof body?.detail === "string"
      ? body.detail.trim()
      : Array.isArray(body?.detail)
        ? body.detail
            .map((item: { msg?: string }) => item?.msg)
            .filter(Boolean)
            .join("；")
        : ""
  const apiMessage = nestedMessage || detail
  const requestId = error.response?.headers["x-request-id"] ?? body?.request_id
  const messages: Record<number, string> = { 400: "请求参数无效", 401: "需要身份认证", 403: "没有操作权限", 404: "资源不存在", 409: "资源冲突或重复", 422: "输入验证失败", 429: "请求过于频繁" }
  const message = apiMessage || (status ? messages[status] ?? (status >= 500 ? "后端服务异常" : "请求失败") : error.code === "ECONNABORTED" ? "请求超时" : "无法连接后端服务")
  return new ApiError(message, status, code, typeof requestId === "string" ? requestId : undefined)
}

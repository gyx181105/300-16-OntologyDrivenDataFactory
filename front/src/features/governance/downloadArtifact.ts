import { apiClient } from "@/api/client"

/** 通过鉴权 cookie 拉取二进制产物并触发浏览器下载。 */
export async function downloadArtifact(path: string, fallbackName: string) {
  const response = await apiClient.get<Blob>(path, {
    responseType: "blob",
    timeout: 120_000,
  })
  const header = response.headers["content-disposition"] as string | undefined
  const matched = header?.match(/filename\*=UTF-8''([^;]+)|filename="?([^";]+)"?/i)
  const raw = matched?.[1] || matched?.[2]
  const filename = raw ? decodeURIComponent(raw) : fallbackName
  const url = URL.createObjectURL(response.data)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

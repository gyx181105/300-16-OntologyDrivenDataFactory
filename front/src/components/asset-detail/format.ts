export function shortId(id: string, len = 8) {
  return id.slice(0, len)
}

export function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

export function formatRows(n: number) {
  return n.toLocaleString("zh-CN")
}

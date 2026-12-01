export function fmtNum(
  n: number | null | undefined,
  maximumFractionDigits?: number,
): string {
  if (n == null) return "-"
  return maximumFractionDigits == null
    ? n.toLocaleString("zh-CN")
    : n.toLocaleString("zh-CN", { maximumFractionDigits })
}

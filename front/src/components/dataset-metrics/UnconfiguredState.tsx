export function UnconfiguredState({ title, reason }: { title: string; reason?: string | null }) {
  return (
    <div className="rounded-md border border-dashed border-outline-variant/60 bg-surface-container-low/20 px-4 py-8 text-center">
      <div className="text-sm font-medium text-on-surface">{title}</div>
      <p className="mt-2 text-sm text-on-surface-variant">{reason || "暂无数据 / 未配置"}</p>
    </div>
  )
}

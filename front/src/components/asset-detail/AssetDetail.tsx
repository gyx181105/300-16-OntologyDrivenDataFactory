import type { ReactNode } from "react"
import { AssetDetailHeader } from "./AssetDetailHeader"
import { AssetSchemaTable } from "./AssetSchemaTable"
import type { AssetSummary } from "./types"

/** 资产详情主构图：标题元信息 + 操作区 + 结构表 + 可选扩展区 */
export function AssetDetail({
  asset,
  actions,
  footer,
  children,
}: {
  asset: AssetSummary
  actions?: ReactNode
  /** 结构表下方扩展（质量、血缘等由调用方注入） */
  footer?: ReactNode
  children?: ReactNode
}) {
  return (
    <div className="space-y-5">
      <AssetDetailHeader asset={asset} actions={actions} />
      {children}
      <section className="space-y-2">
        <h2 className="text-sm font-medium">数据结构</h2>
        <AssetSchemaTable fields={asset.manifest.schema} />
      </section>
      {footer}
    </div>
  )
}

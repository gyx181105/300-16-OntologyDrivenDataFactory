import type { ReactNode } from "react"
import { AssetMetaSummary } from "./AssetMetaSummary"
import type { AssetSummary } from "./types"

export function AssetDetailHeader({
  asset,
  actions,
}: {
  asset: AssetSummary
  actions?: ReactNode
}) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-3">
      <div className="min-w-0">
        <h1 className="truncate text-lg font-medium">{asset.name}</h1>
        <AssetMetaSummary asset={asset} className="mt-1" />
      </div>
      {actions ? (
        <div className="flex flex-wrap items-center gap-2">{actions}</div>
      ) : null}
    </div>
  )
}

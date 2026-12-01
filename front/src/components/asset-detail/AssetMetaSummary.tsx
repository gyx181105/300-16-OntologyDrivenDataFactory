import { formatRows, shortId } from "./format"
import type { AssetSummary } from "./types"

export function AssetMetaSummary({
  asset,
  className = "",
}: {
  asset: AssetSummary
  className?: string
}) {
  const m = asset.manifest
  return (
    <p className={"text-xs text-muted-foreground " + className}>
      v{m.version} · {formatRows(m.rows)} 行 · {m.schema.length} 字段 · 任务{" "}
      <span className="font-mono">{shortId(asset.job_id)}</span> · 本体{" "}
      {m.ontology_version} · 策略 {m.policy_version}
    </p>
  )
}

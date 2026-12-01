import { Link } from "react-router-dom"
import { Button } from "@/components/ui/button"
import type { AssetLineage } from "./types"

function shortHash(value: string | undefined) {
  if (!value) return "—"
  return value.length <= 12 ? value : value.slice(0, 12) + "…"
}

/** 注册资产上的结构血缘摘要：流向 + 摘要哈希 + 跳转完整血缘 */
export function AssetLineageSummary({
  lineage,
  jobId,
  integrity,
}: {
  lineage: AssetLineage
  jobId: string
  integrity?: string
}) {
  const failedOps = lineage.nodes.filter((n) => n.failed_count > 0).length
  return (
    <section className="space-y-3 rounded-md border p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-medium">数据血缘</h2>
          <p className="mt-1 text-xs text-muted-foreground">
            本体 {lineage.ontology_id} / {lineage.ontology_version} · 策略{" "}
            {lineage.policy_version}
            {integrity ? ` · 完整性 ${integrity === "verified" ? "已校验" : integrity}` : ""}
          </p>
        </div>
        <Button asChild size="sm" variant="outline">
          <Link to="/lineage" state={{ jobId }}>
            查看完整血缘
          </Link>
        </Button>
      </div>

      <div className="flex flex-wrap items-center gap-2 text-xs">
        {[
          ["输入快照", "snapshot"],
          ["治理执行", "run"],
          ["合格产物", "out"],
          ["隔离产物", "q"],
        ].map(([label, key], i) => (
          <div key={key} className="flex items-center gap-2">
            {i > 0 && <span className="text-muted-foreground">→</span>}
            <span className="rounded border px-2.5 py-1.5">{label}</span>
          </div>
        ))}
      </div>

      <div className="grid gap-2 sm:grid-cols-3">
        {[
          ["字段", lineage.fields.length],
          ["治理算子", lineage.nodes.length],
          ["有隔离算子", failedOps],
        ].map(([k, v]) => (
          <div key={String(k)} className="rounded border px-3 py-2">
            <p className="text-xs text-muted-foreground">{k}</p>
            <p className="text-lg tabular-nums">{v}</p>
          </div>
        ))}
      </div>

      <div className="space-y-1 text-xs">
        {[
          ["输入摘要", lineage.input_hash],
          ["执行摘要", lineage.execution_hash],
          ["输出摘要", lineage.output_hash],
          ["隔离摘要", lineage.quarantine_hash],
        ].map(([k, v]) => (
          <p key={k} className="break-all">
            <span className="text-muted-foreground">{k}：</span>
            <span className="font-mono" title={v}>
              {shortHash(v)}
            </span>
          </p>
        ))}
      </div>
    </section>
  )
}

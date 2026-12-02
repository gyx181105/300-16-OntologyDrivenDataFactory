import { useState } from "react"
import { Link } from "react-router-dom"
import { useMutation } from "@tanstack/react-query"
import { Button } from "@/components/ui/button"
import { GirQualityReport } from "./GirQualityReport"
import { GirV2ExecutionProgressPanel } from "./GirV2ExecutionProgress"
import { downloadArtifact } from "./downloadArtifact"
import type { RulePack } from "@/features/rule-catalog/types"

type GirNode = {
  node_id: string
  depends_on?: string[]
  operator: { kind: string; field_id: string }
}

type ResultTab = "quality" | "process"

/** 治理完成后的结果枢纽：质量 / 过程 + 带 jobId 的下游出口（血缘仅跳转）。 */
export function GovernanceResultHub({
  base,
  jobId,
  datasetId,
  nodes,
  columns,
  pack,
  defaultTab = "quality",
}: {
  base: string
  jobId: string
  datasetId: string
  nodes: GirNode[]
  columns: Record<string, string>
  pack?: RulePack | null
  defaultTab?: ResultTab
}) {
  const [tab, setTab] = useState<ResultTab>(defaultTab)

  const download = useMutation({
    mutationFn: async () =>
      downloadArtifact(
        base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/download",
        "governed.csv",
      ),
  })

  const handoff = { jobId }

  return (
    <section className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant={tab === "quality" ? "default" : "outline"}
          onClick={() => setTab("quality")}
        >
          清洗质量
        </Button>
        <Button
          variant={tab === "process" ? "default" : "outline"}
          onClick={() => setTab("process")}
        >
          清洗过程
        </Button>
        <Button
          variant="outline"
          disabled={download.isPending}
          onClick={() => download.mutate()}
        >
          {download.isPending ? "下载中…" : "下载 CSV"}
        </Button>
        <Button asChild variant="outline">
          <Link to="/exports" state={handoff}>
            注册资产
          </Link>
        </Button>
        <Button asChild variant="outline">
          <Link to="/lineage" state={handoff}>
            查看血缘
          </Link>
        </Button>
        <Button asChild variant="outline">
          <Link to="/quality" state={handoff}>
            质量页打开
          </Link>
        </Button>
      </div>

      {download.isError && (
        <p role="alert" className="text-sm text-destructive">
          {download.error.message}
        </p>
      )}

      {tab === "quality" ? (
        <GirQualityReport
          base={base}
          jobId={jobId}
          datasetId={datasetId}
          nodes={nodes}
          columns={columns}
          pack={pack}
        />
      ) : (
        <GirV2ExecutionProgressPanel
          base={base}
          jobId={jobId}
          steps={nodes.map((n) => ({
            node_id: n.node_id,
            depends_on: n.depends_on ?? [],
            operator: n.operator,
          }))}
          columns={columns}
        />
      )}
    </section>
  )
}

import { useMemo } from "react"
import { useQuery } from "@tanstack/react-query"
import { apiClient } from "@/api/client"
import { ErrorState } from "@/components/common/ErrorState"
import { QualityReport } from "@/components/quality-report"
import type { RulePack } from "@/features/rule-catalog/types"
import {
  girBatchSteps,
  girDeclaredTests,
  girFailures,
  girSubject,
  mergeDeclaredTests,
  packDeclaredTests,
} from "./gir-quality"

type GirNode = {
  node_id: string
  operator: { kind: string; field_id: string }
}

type Report = {
  quality: {
    total_rows: number
    passed_rows: number
    rejected_rows: number
    pass_ratio: number | null
    rules: {
      node_id: string
      failed_rows: number
      failure_ratio: number | null
    }[]
  }
}

export function GirQualityReport({
  base,
  jobId,
  datasetId,
  datasetLabel,
  nodes,
  columns,
  pack,
}: {
  base: string
  jobId: string
  datasetId: string
  datasetLabel?: string
  nodes: GirNode[]
  columns: Record<string, string>
  pack?: RulePack | null
}) {
  const q = useQuery({
    queryKey: ["gir-v2-result", base, jobId],
    queryFn: async () =>
      (
        await apiClient.get<Report>(
          base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/result",
        )
      ).data,
  })

  const subject = useMemo(
    () => girSubject(datasetId, datasetLabel),
    [datasetId, datasetLabel],
  )
  const declaredTests = useMemo(
    () =>
      mergeDeclaredTests(
        packDeclaredTests(pack),
        girDeclaredTests(nodes, columns),
      ),
    [pack, nodes, columns],
  )
  const failures = useMemo(
    () =>
      q.data
        ? girFailures(nodes, columns, q.data.quality.rules)
        : [],
    [q.data, nodes, columns],
  )
  const batchSteps = useMemo(() => {
    if (!q.data) return []
    return girBatchSteps({
      totalRows: q.data.quality.total_rows,
      passedRows: q.data.quality.passed_rows,
      rejectedRows: q.data.quality.rejected_rows,
      stepCount: nodes.length,
    })
  }, [q.data, nodes.length])

  if (q.isError)
    return <ErrorState error={q.error} onRetry={() => void q.refetch()} />
  if (!q.data)
    return (
      <p className="text-sm text-muted-foreground">加载数据质量报告…</p>
    )

  const rejected = q.data.quality.rejected_rows
  const taskStatus = rejected > 0 ? "failed" : "succeeded"

  return (
    <section className="rounded-md border p-4">
      <QualityReport
        subjects={[subject]}
        subjectId={subject.id}
        onSelectSubject={() => undefined}
        objectLabel={subject.label.split(" · ")[0]}
        reportTitle="治理质量评估"
        toolchainName="odge-gir-v2"
        declaredTests={declaredTests}
        failures={failures}
        taskStatus={taskStatus}
        taskLabel={`治理任务 · ${jobId.slice(0, 8)}`}
        batchSteps={batchSteps}
        pipelineVersion="GIR v2 · 规则包治理"
        baselineScope="odge-gir-v2"
        evidenceEmptyHint="执行证据来自本次治理任务结果。"
        evidenceActionLabel="下载合格产物"
      />
    </section>
  )
}

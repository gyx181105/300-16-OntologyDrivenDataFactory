import { Link } from "react-router-dom"
import { useState } from "react"
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { GirV2ResultMetrics } from "./GirV2Result"
import {
  GirV2ExecutionProgressPanel,
  GirV2RunPhases,
  type RunPhase,
} from "./GirV2ExecutionProgress"
import { GirQualityReport } from "./GirQualityReport"
import { downloadArtifact } from "./downloadArtifact"
import type { Policy, PolicyOps } from "./policy-model"
import {
  listRulePacks,
  STANDARD_CLEAN_PACK_ID,
} from "@/features/rule-catalog/store"
import type { RulePack } from "@/features/rule-catalog/types"

type Preview = {
  dag: {
    nodes: {
      node_id: string
      concept_id: string
      review_id: string
      depends_on: string[]
      operator: { kind: string; field_id: string }
    }[]
  }
  columns: Record<string, string>
  execution_hash: string
}

type PromoteResult = {
  ontology_id: string
  ontology_version: string
  policy_version: string
  promoted_fields: number
  bindings: {
    field_id: string
    field_name: string
    concept_id: string
    feedback_id: string
  }[]
  policies: {
    concept_id: string
    normalize: PolicyOps["normalize"]
    cast: PolicyOps["cast"]
    required: boolean
    redact: boolean
  }[]
}

type JobRow = {
  id: string
  status: string
  execution_hash: string
  preview: Preview
}

function apiErrorMessage(error: unknown, fallback: string) {
  const raw =
    error instanceof Error && error.message.trim() ? error.message.trim() : ""
  if (!raw) return fallback
  if (raw.includes("尚无本体草案") || raw.includes("本体草案")) {
    return "请先在「识别与审核」确认字段后再治理"
  }
  return raw
}

type FeedbackRow = {
  feedback_id: string
  field_id: string
  field_name: string
  concept_id: string | null
  decision?: string
}

type OntologySnap = {
  ontology_id: string
  version: string
}

async function loadExistingBindings(base: string): Promise<PromoteResult> {
  const [ontology, feedback] = await Promise.all([
    apiClient.get<OntologySnap>(base + "/ontology"),
    apiClient.get<FeedbackRow[]>(base + "/feedback"),
  ])
  const bindings = feedback.data
    .filter((r) => r.concept_id && r.decision !== "reject")
    .map((r) => ({
      field_id: r.field_id,
      field_name: r.field_name,
      concept_id: r.concept_id as string,
      feedback_id: r.feedback_id,
    }))
  const latest = new Map<string, (typeof bindings)[number]>()
  for (const b of bindings) {
    if (!latest.has(b.field_id)) latest.set(b.field_id, b)
  }
  const uniq = [...latest.values()]
  const conceptIds = [...new Set(uniq.map((b) => b.concept_id))]
  return {
    ontology_id: ontology.data.ontology_id,
    ontology_version: ontology.data.version,
    policy_version: "feedback-1",
    promoted_fields: uniq.length,
    bindings: uniq,
    policies: conceptIds.map((concept_id) => ({
      concept_id,
      normalize: "trim" as const,
      cast: null,
      required: true,
      redact: false,
    })),
  }
}

function hasOps(ops: PolicyOps) {
  return Boolean(ops.normalize || ops.cast || ops.required || ops.redact)
}

function policiesFromPack(pack: RulePack, promote: PromoteResult): Policy[] {
  const byField = new Map(
    promote.bindings.map((b) => [b.field_name, b.concept_id]),
  )
  const next = new Map<string, PolicyOps>()
  for (const p of promote.policies) {
    next.set(p.concept_id, {
      normalize: p.normalize === "trim" ? "trim" : p.normalize,
      cast: p.cast,
      required: p.required,
      redact: p.redact,
    })
  }
  const boundConcepts = [...new Set(promote.bindings.map((b) => b.concept_id))]
  const boundSet = new Set(boundConcepts)

  const applyOps = (conceptId: string, ops: PolicyOps) => {
    if (!boundSet.has(conceptId) || !hasOps(ops)) return
    next.set(conceptId, {
      normalize: ops.normalize,
      cast: ops.cast,
      required: ops.required,
      redact: ops.redact,
    })
  }

  // 先套用通配（*），再被具体字段/概念覆盖
  for (const item of pack.items) {
    if (item.target.kind !== "concept_label" || item.target.value !== "*") continue
    for (const conceptId of boundConcepts) applyOps(conceptId, item.ops)
  }
  for (const item of pack.items) {
    let conceptId: string | undefined
    if (item.target.kind === "field_name") {
      conceptId = byField.get(item.target.value)
    } else if (item.target.kind === "concept_id") {
      conceptId = item.target.value
    } else if (
      item.target.kind === "concept_label" &&
      item.target.value !== "*"
    ) {
      continue
    } else {
      continue
    }
    if (conceptId) applyOps(conceptId, item.ops)
  }
  return [...next.entries()]
    .filter(([cid]) => boundSet.has(cid))
    .map(([concept_id, ops]) => ({
      concept_id,
      normalize: ops.normalize === "trim" ? "trim" : null,
      cast: ops.cast,
      required: ops.required,
      redact: ops.redact,
    }))
    .filter((p) => p.normalize || p.cast || p.required || p.redact)
}

function Planner({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
}) {
  const base =
    "/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId)
  const queryClient = useQueryClient()
  const packs = listRulePacks()
  const [packId, setPackId] = useState(
    () =>
      packs.find((p) => p.id === STANDARD_CLEAN_PACK_ID)?.id ??
      packs[0]?.id ??
      "",
  )
  const [status, setStatus] = useState("")
  const [phase, setPhase] = useState<RunPhase>("idle")
  const [resultJobId, setResultJobId] = useState("")
  const [resultTab, setResultTab] = useState<"quality" | "process">("quality")

  const pack = packs.find((p) => p.id === packId) ?? null

  const jobs = useQuery({
    queryKey: ["gir-v2-jobs", projectId, datasetId],
    queryFn: async () =>
      (await apiClient.get<JobRow[]>(base + "/gir-v2/jobs")).data,
  })

  // 默认展示最近一次已完成结果，无需任务列表
  const latestDone =
    jobs.data?.find((j) => j.id === resultJobId && j.status === "validated") ||
    jobs.data?.find((j) => j.status === "validated")

  const run = useMutation({
    mutationFn: async () => {
      if (!pack) throw new Error("请先选择治理规则包")
      setPhase("prepare")
      setStatus("正在准备字段映射…")
      let promote: PromoteResult
      try {
        promote = (
          await apiClient.post<PromoteResult>(
            base + "/table-ontology/draft/promote-to-gir",
          )
        ).data
      } catch (error) {
        const msg = apiErrorMessage(error, "")
        if (
          msg.includes("识别与审核") ||
          (error instanceof Error &&
            (error.message.includes("尚无本体草案") ||
              error.message.includes("本体草案")))
        ) {
          promote = await loadExistingBindings(base)
        } else {
          throw new Error(msg || "无法准备字段映射")
        }
      }
      if (!promote.bindings?.length) {
        throw new Error("没有可治理的已确认字段，请先完成字段审核")
      }

      const policies = policiesFromPack(pack, promote)
      if (!policies.length) {
        throw new Error(
          "规则包与已确认字段对不上。请在规则库用字段名配置处理，或先确认对应字段。",
        )
      }

      setPhase("compile")
      setStatus(`编译计划（${policies.length} 个概念）…`)
      const policyBody = {
        ontology_id: promote.ontology_id,
        ontology_version: promote.ontology_version,
        policy_version: pack.version || promote.policy_version || "1.0.0",
        policies,
      }
      const preview = (
        await apiClient.post<Preview>(base + "/gir-v2/preview", policyBody)
      ).data

      setPhase("execute")
      setStatus("正在执行治理…")
      const job = (
        await apiClient.post<JobRow>(base + "/gir-v2/jobs", {
          policy: policyBody,
          execution_hash: preview.execution_hash,
        })
      ).data

      await apiClient.post(
        base + "/gir-v2/jobs/" + encodeURIComponent(job.id) + "/approve",
        { execution_hash: job.execution_hash },
      )
      await apiClient.post(
        base + "/gir-v2/jobs/" + encodeURIComponent(job.id) + "/execute",
        { execution_hash: job.execution_hash },
        { timeout: 120000 },
      )
      return { jobId: job.id, ops: job.preview.dag.nodes.length }
    },
    onSuccess: ({ jobId, ops }) => {
      setResultJobId(jobId)
      setPhase("done")
      setStatus(`治理完成 · 共处理 ${ops} 步`)
      void queryClient.invalidateQueries({
        queryKey: ["gir-v2-ontology", projectId, datasetId],
      })
      void jobs.refetch()
    },
    onError: () => {
      setPhase("error")
      setStatus("")
      void jobs.refetch()
    },
  })

  const download = useMutation({
    mutationFn: async (jobId: string) =>
      downloadArtifact(
        base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/download",
        `processed-${jobId.slice(0, 8)}.parquet`,
      ),
  })

  const busy = run.isPending || download.isPending

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-lg font-medium">治理生产</h1>
        <p className="text-sm text-muted-foreground">
          选规则包后点「开始治理」，自动执行并给出结果。
        </p>
      </div>

      <section className="space-y-3 rounded-md border p-4">
        <div className="flex flex-wrap items-center gap-2">
          <select
            aria-label="治理规则包"
            className="min-w-[240px] flex-1 rounded border bg-background px-3 py-2 text-sm"
            value={packId}
            disabled={busy}
            onChange={(e) => setPackId(e.target.value)}
          >
            <option value="">选择治理规则…</option>
            {packs.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} · v{p.version}
              </option>
            ))}
          </select>
          <Button asChild variant="outline" disabled={busy}>
            <Link to="/rules">规则库</Link>
          </Button>
          <Button disabled={busy || !packId} onClick={() => run.mutate()}>
            {run.isPending
              ? "治理执行中…"
              : latestDone
                ? "再次治理"
                : "开始治理"}
          </Button>
        </div>

        {pack && (
          <p className="text-sm text-muted-foreground">
            当前规则：{pack.name} · v{pack.version} · {pack.items.length} 条
          </p>
        )}

        {(run.isPending ||
          phase === "error" ||
          phase === "done" ||
          !!latestDone) && (
          <div className="space-y-3">
            <GirV2RunPhases
              phase={
                run.isPending
                  ? phase
                  : phase === "error"
                    ? "error"
                    : "done"
              }
            />
            <GirV2ResultMetrics
              base={base}
              jobId={latestDone?.id}
              phase={
                run.isPending
                  ? phase
                  : phase === "error"
                    ? "error"
                    : "done"
              }
              pending={run.isPending}
            />
          </div>
        )}

        {status && (
          <p role="status" className="text-sm text-muted-foreground">
            {status}
          </p>
        )}
        {run.isError && (
          <p role="alert" className="text-sm text-destructive">
            {apiErrorMessage(run.error, "治理失败")}
          </p>
        )}
      </section>

      {latestDone && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            <Button
              variant={resultTab === "quality" ? "default" : "outline"}
              onClick={() => setResultTab("quality")}
            >
              清洗质量
            </Button>
            <Button
              variant={resultTab === "process" ? "default" : "outline"}
              onClick={() => setResultTab("process")}
            >
              清洗过程
            </Button>
            <Button
              variant="outline"
              disabled={download.isPending}
              onClick={() => download.mutate(latestDone.id)}
            >
              {download.isPending ? "下载中…" : "下载 Parquet"}
            </Button>
            <Button asChild variant="outline">
              <Link to="/exports" state={{ jobId: latestDone.id }}>
                注册资产
              </Link>
            </Button>
          </div>
          {download.isError && (
            <p role="alert" className="text-sm text-destructive">
              {download.error.message}
            </p>
          )}
          {resultTab === "quality" ? (
            <GirQualityReport
              base={base}
              jobId={latestDone.id}
              datasetId={datasetId}
              nodes={latestDone.preview.dag.nodes}
              columns={latestDone.preview.columns}
              pack={pack}
            />
          ) : (
            <GirV2ExecutionProgressPanel
              base={base}
              jobId={latestDone.id}
              steps={latestDone.preview.dag.nodes}
              columns={latestDone.preview.columns}
            />
          )}
        </section>
      )}
    </div>
  )
}

export function GirV2Page() {
  return (
    <WorkspaceLayout hideHeading title="治理生产">
      <DatasetSelector>
        {(projectId, datasetId) => (
          <Planner
            key={projectId + ":" + datasetId}
            projectId={projectId}
            datasetId={datasetId}
          />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

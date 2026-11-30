import { useAuth } from "@/features/auth/AuthGate"
import { useState } from "react"
import { apiClient } from "@/api/client"
import { ApiError } from "@/api/errors"
import { Button } from "@/components/ui/button"
import type { GIRPlan, Policies } from "@/types/gir"

interface Job {
  id: string
  status: string
  plan: GIRPlan
  plan_hash: string
  input_hash: string
  report: Record<string, unknown> | null
}

interface LogEntry {
  at: string
  kind: "list" | "create" | "approve" | "execute"
  message: string
}

interface ArtifactInfo {
  uri?: string
  rows?: number
  sha256?: string
}

function num(value: unknown): number | undefined {
  return typeof value === "number" && Number.isFinite(value) ? value : undefined
}

function asArtifacts(value: unknown): Record<string, ArtifactInfo> | undefined {
  if (!value || typeof value !== "object") return undefined
  return value as Record<string, ArtifactInfo>
}

function ReportSummary({ report }: { report: Record<string, unknown> }) {
  const total = num(report.total_rows)
  const passed = num(report.passed_rows)
  const rejected = num(report.rejected_rows)
  const ratio = num(report.pass_ratio)
  const failures = Array.isArray(report.rule_failures) ? report.rule_failures : []
  const lineage = report.lineage && typeof report.lineage === "object"
    ? report.lineage as Record<string, unknown>
    : undefined
  const artifacts = asArtifacts(lineage?.artifacts)

  return (
    <section className="space-y-2">
      <h3 className="font-medium">质量报告与产物血缘</h3>
      <ul className="space-y-1 text-sm">
        <li>总行数：{total ?? "—"}</li>
        <li>通过：{passed ?? "—"} · 隔离：{rejected ?? "—"}</li>
        <li>通过率：{ratio == null ? "—" : `${(ratio * 100).toFixed(1)}%`}</li>
      </ul>
      {failures.length > 0 && (
        <div className="text-xs">
          <p className="font-medium">规则失败</p>
          <ul className="mt-1 space-y-1">
            {failures.map((item, index) => {
              const pair = Array.isArray(item) ? item : [String(item), ""]
              return <li key={index} className="break-all">{String(pair[0])} · {String(pair[1])} 行</li>
            })}
          </ul>
        </div>
      )}
      {artifacts && (
        <div className="text-xs">
          <p className="font-medium">产物</p>
          <ul className="mt-1 space-y-2">
            {Object.entries(artifacts).map(([name, info]) => (
              <li key={name} className="break-all">
                <span className="font-medium">{name}</span>
                {" · "}rows={info.rows ?? "—"}
                {info.uri ? ` · ${info.uri}` : ""}
                {info.sha256 ? ` · sha256=${info.sha256}` : ""}
              </li>
            ))}
          </ul>
        </div>
      )}
      <details>
        <summary className="text-sm">原始报告 JSON</summary>
        <pre className="max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">
          {JSON.stringify(report, null, 2)}
        </pre>
      </details>
    </section>
  )
}

export function JobConsole({
  projectId,
  datasetId,
  policies,
}: {
  projectId: string
  datasetId: string
  policies: Policies
}) {
  const user = useAuth()
  const [jobs, setJobs] = useState<Job[]>([])
  const [job, setJob] = useState<Job | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState("")
  const [logs, setLogs] = useState<LogEntry[]>([])
  const base =
    "/jobs/projects/" +
    encodeURIComponent(projectId) +
    "/datasets/" +
    encodeURIComponent(datasetId)

  function appendLog(kind: LogEntry["kind"], message: string) {
    const at = new Date().toLocaleTimeString()
    setLogs((prev) => [...prev.slice(-49), { at, kind, message }])
  }

  async function action(kind: "list" | "create" | "approve" | "execute") {
    setBusy(true)
    setError("")
    const config = { timeout: 120000 }
    try {
      if (kind === "list") {
        const rows = (await apiClient.get<Job[]>(base, config)).data
        setJobs(rows)
        setJob(null)
        appendLog(kind, `刷新任务列表 · ${rows.length} 条`)
      } else if (kind === "create") {
        const created = (await apiClient.post<Job>(base, { policies }, config)).data
        setJob(created)
        appendLog(kind, `创建任务 ${created.id} · ${created.status}`)
      } else if (job) {
        const path = base + "/" + encodeURIComponent(job.id) + "/" + kind
        const updated = (
          await apiClient.post<Job>(
            path,
            kind === "approve" ? { plan_hash: job.plan_hash } : null,
            config,
          )
        ).data
        setJob(updated)
        const reportHint =
          kind === "execute" && updated.report
            ? ` · 通过 ${String(updated.report.passed_rows ?? "—")}/${String(updated.report.total_rows ?? "—")}`
            : ""
        appendLog(kind, `${kind === "approve" ? "审核批准" : "执行治理"} ${updated.id} · ${updated.status}${reportHint}`)
      }
    } catch (err) {
      const message =
        err instanceof ApiError
          ? `${err.status ? `HTTP ${err.status} · ` : ""}${err.message}${err.requestId ? ` · 请求编号 ${err.requestId}` : ""}`
          : "请求失败：请检查角色凭证、任务状态或后端日志。执行超时后请先刷新任务列表。"
      setError(message)
      appendLog(kind, `失败 · ${message}`)
    } finally {
      setBusy(false)
    }
  }

  const role = user?.role
  const canOperate = role === "admin" || role === "operator"
  const canReview = role === "admin" || role === "reviewer"

  return (
    <section className="space-y-3 rounded border p-4">
      <h2 className="font-medium">治理任务与执行</h2>
      <p className="text-xs text-muted-foreground">当前角色：{role}</p>
      <div className="flex flex-wrap gap-2">
        <Button disabled={busy} onClick={() => void action("list")}>
          刷新任务
        </Button>
        <Button
          disabled={busy || !canOperate || !Object.keys(policies).length}
          onClick={() => void action("create")}
        >
          创建持久化任务
        </Button>
      </div>
      {error && (
        <p role="alert" className="text-sm text-red-600">
          {error}
        </p>
      )}
      {logs.length > 0 && (
        <div className="rounded border bg-muted/30 p-2">
          <p className="mb-1 text-xs font-medium">执行过程</p>
          <ul className="max-h-40 space-y-1 overflow-auto font-mono text-xs">
            {logs.map((entry, index) => (
              <li key={`${entry.at}-${entry.kind}-${index}`}>
                [{entry.at}] {entry.kind} · {entry.message}
              </li>
            ))}
          </ul>
        </div>
      )}
      <div className="max-h-48 overflow-auto">
        {jobs.map((j) => (
          <button
            key={j.id}
            disabled={busy}
            className="block w-full border-b p-2 text-left text-xs"
            onClick={() => setJob(j)}
          >
            {j.id} · {j.status}
          </button>
        ))}
      </div>
      {job && (
        <div className="space-y-2">
          <p className="text-sm">任务状态：{job.status}</p>
          <p className="break-all text-xs">计划摘要：{job.plan_hash}</p>
          <p className="break-all text-xs">输入摘要：{job.input_hash}</p>
          <details open>
            <summary>持久化治理规则</summary>
            <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-all text-xs">
              {JSON.stringify(job.plan.rules, null, 2)}
            </pre>
          </details>
          <div className="flex gap-2">
            <Button
              disabled={busy || !canReview || job.status !== "review_required"}
              onClick={() => void action("approve")}
            >
              审核并批准
            </Button>
            <Button
              disabled={busy || !canOperate || job.status !== "approved"}
              onClick={() => void action("execute")}
            >
              执行治理
            </Button>
          </div>
          {job.report && <ReportSummary report={job.report} />}
        </div>
      )}
    </section>
  )
}

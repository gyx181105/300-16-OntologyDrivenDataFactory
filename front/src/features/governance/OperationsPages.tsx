import { useState } from "react"
import { useQuery } from "@tanstack/react-query"
import { Link, useLocation } from "react-router-dom"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { useProductionProgress } from "@/hooks/use-production-progress"
import { GirQualityReport } from "./GirQualityReport"

type JobPreview = {
  dag: {
    nodes: {
      node_id: string
      operator: { kind: string; field_id: string }
    }[]
  }
  columns: Record<string, string>
}

type Job = {
  id: string
  status: string
  creator_id: string
  execution_hash: string
  preview: JobPreview
  approval: { reviewer_id: string; approved_at: string } | null
}

type Feedback = {
  feedback_id?: string
  field_id: string
  field_name: string
  concept_id: string | null
  decision: string
  reviewer_id: string
  reviewed_at: string
  ontology_version: string
}

const statuses: Record<string, string> = {
  review_required: "待审批",
  approved: "已审批",
  running: "执行中",
  validated: "已完成",
  failed: "失败",
}
const decisions: Record<string, string> = {
  accept: "接受",
  correct: "纠正",
  reject: "拒绝",
}

const basePath = (p: string, d: string) =>
  "/projects/" + encodeURIComponent(p) + "/datasets/" + encodeURIComponent(d)

function useJobs(base: string) {
  return useQuery({
    queryKey: ["operations-jobs", base],
    queryFn: async () =>
      (await apiClient.get<Job[]>(base + "/gir-v2/jobs")).data,
  })
}

function Jobs({ base }: { base: string }) {
  const q = useJobs(base)
  const [filter, setFilter] = useState("all")
  const [selected, setSelected] = useState("")
  const rows = q.data?.filter((j) => filter === "all" || j.status === filter) ?? []
  const job = rows.find((j) => j.id === selected) ?? rows[0]
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap gap-2">
        {Object.entries(statuses).map(([k, v]) => (
          <button
            key={k}
            className="min-w-28 rounded-md border p-3 text-left"
            onClick={() => setFilter(k)}
          >
            <span className="block text-xs text-muted-foreground">{v}</span>
            <span className="text-xl tabular-nums">
              {q.data ? q.data.filter((j) => j.status === k).length : "—"}
            </span>
          </button>
        ))}
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="任务状态"
          className="rounded border bg-background p-2 text-sm"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        >
          <option value="all">全部任务</option>
          {Object.entries(statuses).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <Button
          variant="outline"
          onClick={() => void q.refetch()}
          disabled={q.isFetching}
        >
          刷新
        </Button>
        <Link to="/gir-v2" className="text-sm underline">
          治理编译器 →
        </Link>
      </div>
      {q.isError ? (
        <p role="alert" className="text-destructive">
          {q.error.message}
        </p>
      ) : q.isPending ? (
        <p>加载任务…</p>
      ) : (
        <>
          <p className="text-xs text-muted-foreground">
            最近30项治理任务 · 当前筛选 {rows.length} 项
          </p>
          <div className="overflow-auto rounded-md border">
            <table className="w-full text-left text-sm">
              <thead>
                <tr>
                  {["任务", "状态", "创建人", "操作"].map((t) => (
                    <th key={t} className="p-3">
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((j) => (
                  <tr
                    key={j.id}
                    className={
                      "border-t " + (job?.id === j.id ? "bg-muted" : "")
                    }
                  >
                    <td className="p-3 font-mono">{j.id}</td>
                    <td className="p-3">{statuses[j.status] ?? j.status}</td>
                    <td className="p-3">{j.creator_id}</td>
                    <td className="p-3">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setSelected(j.id)}
                      >
                        详情
                      </Button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            {!rows.length && (
              <p className="p-4 text-sm text-muted-foreground">暂无匹配任务。</p>
            )}
          </div>
          {job && (
            <section className="space-y-2 rounded-md border p-4">
              <h2 className="font-medium">任务详情</h2>
              <p className="text-sm">
                状态：{statuses[job.status] ?? job.status}
              </p>
              <p className="break-all text-xs">
                执行摘要：{job.execution_hash}
              </p>
              {job.approval && (
                <p className="break-all text-xs">
                  审批人：{job.approval.reviewer_id} · {job.approval.approved_at}
                </p>
              )}
              <Link
                className="text-sm underline"
                to={job.status === "validated" ? "/quality" : "/gir-v2"}
                state={
                  job.status === "validated" ? { jobId: job.id } : undefined
                }
              >
                {job.status === "validated"
                  ? "进入质量评估"
                  : "进入治理编译器"}{" "}
                →
              </Link>
            </section>
          )}
        </>
      )}
    </div>
  )
}

function Reviews({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
}) {
  const base = basePath(projectId, datasetId)
  const progress = useProductionProgress(projectId, datasetId)
  const q = useQuery({
    queryKey: ["review-history", base],
    queryFn: async () =>
      (await apiClient.get<Feedback[]>(base + "/feedback")).data,
  })
  const [filter, setFilter] = useState("all")
  const [search, setSearch] = useState("")
  const [page, setPage] = useState(0)
  const rows =
    q.data?.filter(
      (r) =>
        (filter === "all" || r.decision === filter) &&
        [r.field_name, r.field_id, r.concept_id ?? ""]
          .join(" ")
          .toLowerCase()
          .includes(search.toLowerCase()),
    ) ?? []
  const p = progress.data
  const currentPage = Math.min(
    page,
    Math.max(0, Math.ceil(rows.length / 25) - 1),
  )
  return (
    <div className="space-y-4">
      {progress.isError ? (
        <p role="alert" className="text-sm text-destructive">
          {progress.error.message}
        </p>
      ) : (
        p && (
          <section className="space-y-2 rounded-md border p-4">
            <h2 className="font-medium">当前本体版本审核进度</h2>
            <p className="text-xl tabular-nums">
              {Object.keys(p.reviewed).length} / {p.total_fields}
            </p>
            <div className="h-2 overflow-hidden rounded bg-muted">
              <div
                className="h-full bg-emerald-600"
                style={{
                  width:
                    (Object.keys(p.reviewed).length /
                      Math.max(1, p.total_fields)) *
                      100 +
                    "%",
                }}
              />
            </div>
            <p className="text-xs text-muted-foreground">
              已映射 {p.mapped} 个字段，审核进度包含拒绝记录。
            </p>
          </section>
        )
      )}
      <div className="flex flex-wrap gap-2">
        <input
          aria-label="搜索审核记录"
          placeholder="字段或概念"
          className="rounded border bg-background p-2 text-sm"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(0)
          }}
        />
        <select
          aria-label="审核决策"
          className="rounded border bg-background p-2 text-sm"
          value={filter}
          onChange={(e) => {
            setFilter(e.target.value)
            setPage(0)
          }}
        >
          <option value="all">全部决策</option>
          {Object.entries(decisions).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
        <Button
          variant="outline"
          onClick={() => {
            void q.refetch()
            void progress.refetch()
          }}
        >
          刷新
        </Button>
        <Link className="self-center text-sm underline" to="/cognitive-v2">
          继续语义审核 →
        </Link>
      </div>
      {q.isError ? (
        <p role="alert" className="text-destructive">
          {q.error.message}
        </p>
      ) : q.isPending ? (
        <p>加载审核历史…</p>
      ) : (
        <>
          <p className="text-xs text-muted-foreground">
            历史记录（含旧本体版本及重复审核） · 最近1000条 · 匹配 {rows.length}{" "}
            条
          </p>
          <div className="overflow-auto rounded-md border">
            <table className="w-full text-left text-xs">
              <thead>
                <tr>
                  {["字段", "决策", "概念", "本体版本", "审核人", "时间"].map(
                    (t) => (
                      <th key={t} className="p-3">
                        {t}
                      </th>
                    ),
                  )}
                </tr>
              </thead>
              <tbody>
                {rows
                  .slice(currentPage * 25, currentPage * 25 + 25)
                  .map((r, i) => (
                    <tr
                      key={r.feedback_id ?? currentPage * 25 + i}
                      className="border-t"
                    >
                      <td className="p-3">{r.field_name ?? r.field_id}</td>
                      <td className="p-3">
                        {decisions[r.decision] ?? r.decision}
                      </td>
                      <td className="p-3">{r.concept_id ?? "—"}</td>
                      <td className="p-3">{r.ontology_version}</td>
                      <td className="p-3">{r.reviewer_id}</td>
                      <td className="p-3">{r.reviewed_at}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
            {!rows.length && (
              <p className="p-4 text-sm">暂无匹配审核记录。</p>
            )}
          </div>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              disabled={!currentPage}
              onClick={() => setPage(currentPage - 1)}
            >
              上一页
            </Button>
            <span className="text-xs">第 {currentPage + 1} 页</span>
            <Button
              variant="outline"
              disabled={(currentPage + 1) * 25 >= rows.length}
              onClick={() => setPage(currentPage + 1)}
            >
              下一页
            </Button>
          </div>
        </>
      )}
    </div>
  )
}

function QualityPanel({
  base,
  datasetId,
  job,
}: {
  base: string
  datasetId: string
  job: Job
}) {
  return (
    <GirQualityReport
      base={base}
      jobId={job.id}
      datasetId={datasetId}
      nodes={job.preview?.dag?.nodes ?? []}
      columns={job.preview?.columns ?? {}}
    />
  )
}

function Quality({
  base,
  datasetId,
}: {
  base: string
  datasetId: string
}) {
  const location = useLocation()
  const handedOff =
    typeof (location.state as { jobId?: string } | null)?.jobId === "string"
      ? (location.state as { jobId: string }).jobId
      : ""
  const q = useJobs(base)
  const [selected, setSelected] = useState(handedOff)
  const [compare, setCompare] = useState("")
  const rows = q.data?.filter((j) => j.status === "validated") ?? []
  const active =
    rows.find((j) => j.id === selected)?.id ?? rows[0]?.id ?? ""
  const activeJob = rows.find((j) => j.id === active)
  const compareJob = rows.find((j) => j.id === compare)

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <label className="text-sm">已完成任务</label>
        <select
          aria-label="质量报告任务"
          className="rounded border bg-background p-2 text-sm"
          value={active}
          onChange={(e) => {
            setSelected(e.target.value)
            setCompare("")
          }}
        >
          <option value="">请选择</option>
          {rows.map((j) => (
            <option key={j.id} value={j.id}>
              {j.id}
            </option>
          ))}
        </select>
        <Button variant="outline" onClick={() => void q.refetch()}>
          刷新
        </Button>
        <Link
          to="/lineage"
          state={active ? { jobId: active } : undefined}
          className="text-sm underline"
        >
          数据血缘 →
        </Link>
        <Link to="/gir-v2" className="text-sm underline">
          治理生产 →
        </Link>
      </div>
      {q.isError ? (
        <p role="alert" className="text-destructive">
          {q.error.message}
        </p>
      ) : q.isPending ? (
        <p>加载任务…</p>
      ) : !active || !activeJob ? (
        <p className="rounded border p-4 text-sm">
          暂无质量报告，请先执行治理。{" "}
          <Link className="underline" to="/gir-v2">
            前往治理生产
          </Link>
        </p>
      ) : (
        <>
          <label className="flex flex-wrap items-center gap-2 text-sm">
            对照任务
            <select
              className="rounded border bg-background p-2"
              value={compare}
              onChange={(e) => setCompare(e.target.value)}
            >
              <option value="">不对照</option>
              {rows
                .filter((j) => j.id !== active)
                .map((j) => (
                  <option key={j.id} value={j.id}>
                    {j.id}
                  </option>
                ))}
            </select>
          </label>
          <p className="text-xs text-muted-foreground">
            仅对照已配置规则的执行结果；不同策略的通过率不可直接视为质量提升。
          </p>
          <div
            className={
              compare ? "grid gap-4 xl:grid-cols-2" : "space-y-4"
            }
          >
            <div className="min-w-0 space-y-2">
              <p className="break-all text-xs">当前任务：{active}</p>
              <QualityPanel
                base={base}
                datasetId={datasetId}
                job={activeJob}
              />
            </div>
            {compareJob && compare !== active && (
              <div className="min-w-0 space-y-2">
                <p className="break-all text-xs">对照任务：{compare}</p>
                <QualityPanel
                  base={base}
                  datasetId={datasetId}
                  job={compareJob}
                />
              </div>
            )}
          </div>
        </>
      )}
    </div>
  )
}

export function JobsPage() {
  return (
    <WorkspaceLayout
      title="执行任务"
      description="查看当前数据集的治理任务与审批状态"
    >
      <DatasetSelector>
        {(p, d) => <Jobs base={basePath(p, d)} />}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

export function ReviewsPage() {
  return (
    <WorkspaceLayout
      title="人工审核"
      description="审核进度、历史决策与可信映射记录"
    >
      <DatasetSelector>
        {(p, d) => <Reviews projectId={p} datasetId={d} />}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

export function QualityPage() {
  return (
    <WorkspaceLayout
      title="质量评估"
      description="治理规则执行结果与历史任务对照"
    >
      <DatasetSelector>
        {(p, d) => <Quality base={basePath(p, d)} datasetId={d} />}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

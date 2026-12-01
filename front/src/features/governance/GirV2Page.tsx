import { Link, useLocation } from "react-router-dom"
import { useEffect, useMemo, useState } from "react"
import { useQuery, useMutation } from "@tanstack/react-query"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { apiClient } from "@/api/client"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import { GirV2Result } from "./GirV2Result"
import { GirV2Dag } from "./GirV2Dag"
import { GitBranch, ShieldCheck } from "lucide-react"
import type { GirPolicySeed } from "./gir-seed"
import { downloadArtifact } from "./downloadArtifact"
import {
  collapsePolicies,
  describeOps,
  expandPolicies,
  isEmptyOps,
  normalizeSeedPolicy,
  sameOps,
  templateExample,
  templatePipeline,
  type Policy,
  type PolicyOps,
} from "./policy-model"

type Ontology = {
  ontology_id: string
  version: string
  concepts: { concept_id: string; label: string }[]
}
type Preview = {
  dag: {
    policy_version: string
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
  status: string
  execution_enabled: boolean
}

function OpsEditor({
  value,
  onChange,
  disabled,
}: {
  value: PolicyOps
  onChange: (next: PolicyOps) => void
  disabled?: boolean
}) {
  return (
    <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
      <label className="inline-flex items-center gap-1.5">
        <input
          type="checkbox"
          disabled={disabled}
          checked={value.normalize !== null}
          onChange={(e) =>
            onChange({ ...value, normalize: e.target.checked ? "trim" : null })
          }
        />
        去空格
      </label>
      <label className="inline-flex items-center gap-1.5">
        <input
          type="checkbox"
          disabled={disabled}
          checked={value.required}
          onChange={(e) => onChange({ ...value, required: e.target.checked })}
        />
        必填
      </label>
      <label className="inline-flex items-center gap-1.5">
        <input
          type="checkbox"
          disabled={disabled}
          checked={value.redact}
          onChange={(e) => onChange({ ...value, redact: e.target.checked })}
        />
        遮盖
      </label>
      <label className="inline-flex items-center gap-1.5">
        类型
        <select
          aria-label="转换类型"
          disabled={disabled}
          className="rounded border bg-background p-1"
          value={value.cast ?? ""}
          onChange={(e) =>
            onChange({
              ...value,
              cast: (e.target.value || null) as PolicyOps["cast"],
            })
          }
        >
          <option value="">不转换</option>
          {["string", "integer", "decimal", "date"].map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </label>
    </div>
  )
}

function seedToState(seed?: GirPolicySeed | null) {
  const policies = (seed?.policies ?? []).map(normalizeSeedPolicy)
  const collapsed = collapsePolicies(policies)
  return {
    ...collapsed,
    version: seed?.policy_version || "1.0.0",
    seedNote: seed?.promoted_fields
      ? `已晋升 ${seed.promoted_fields} 个字段映射；${collapsed.conceptIds.length} 个概念套用默认模板${
          Object.keys(collapsed.overrides).length
            ? `，另有 ${Object.keys(collapsed.overrides).length} 项覆盖`
            : ""
        }。`
      : "",
  }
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
  const location = useLocation()
  const seed = (location.state as { seed?: GirPolicySeed } | null)?.seed
  const ontology = useQuery({
    queryKey: ["gir-v2-ontology", projectId, datasetId],
    queryFn: async () => (await apiClient.get<Ontology>(base + "/ontology")).data,
  })

  const initial = seedToState(seed)
  const [template, setTemplate] = useState<PolicyOps>(initial.template)
  const [conceptIds, setConceptIds] = useState<string[]>(initial.conceptIds)
  const [overrides, setOverrides] = useState<Record<string, PolicyOps>>(
    initial.overrides,
  )
  const [concept, setConcept] = useState("")
  const [overrideConcept, setOverrideConcept] = useState("")
  const [search, setSearch] = useState("")
  const [version, setVersion] = useState(initial.version)
  const [seedNote, setSeedNote] = useState(initial.seedNote)
  const [showAllConcepts, setShowAllConcepts] = useState(false)

  useEffect(() => {
    if (!seed?.policies?.length) return
    const next = seedToState(seed)
    setTemplate(next.template)
    setConceptIds(next.conceptIds)
    setOverrides(next.overrides)
    setVersion(next.version)
    setSeedNote(next.seedNote)
  }, [seed])

  const policies: Policy[] = useMemo(
    () => expandPolicies(conceptIds, template, overrides),
    [conceptIds, template, overrides],
  )
  const overrideIds = useMemo(() => Object.keys(overrides), [overrides])
  const labelOf = (id: string) =>
    ontology.data?.concepts.find((c) => c.concept_id === id)?.label ?? id

  const listedIds = useMemo(() => {
    const source = showAllConcepts ? conceptIds : overrideIds
    const q = search.trim().toLowerCase()
    if (!q) return source
    return source.filter((id) => {
      const label = labelOf(id).toLowerCase()
      return label.includes(q) || id.toLowerCase().includes(q)
    })
  }, [showAllConcepts, conceptIds, overrideIds, search, ontology.data])

  const preview = useMutation({
    mutationFn: async () => {
      if (!ontology.data) throw new Error("本体尚未加载")
      return (
        await apiClient.post<Preview>(base + "/gir-v2/preview", {
          ontology_id: ontology.data.ontology_id,
          ontology_version: ontology.data.version,
          policy_version: version,
          policies,
        })
      ).data
    },
    onSuccess: () => setStage("preview"),
  })
  const bump = () => preview.reset()
  const setTemplateAndBump = (next: PolicyOps) => {
    setTemplate(next)
    // 与新模板相同的覆盖自动收回
    setOverrides((old) => {
      const cleaned: Record<string, PolicyOps> = {}
      for (const [id, ops] of Object.entries(old)) {
        if (!sameOps(ops, next)) cleaned[id] = ops
      }
      return cleaned
    })
    bump()
  }
  const jobs = useQuery({
    queryKey: ["gir-v2-jobs", projectId, datasetId],
    queryFn: async () =>
      (
        await apiClient.get<
          { id: string; status: string; execution_hash: string; preview: Preview }[]
        >(base + "/gir-v2/jobs")
      ).data,
  })
  const [selectedJob, setSelectedJob] = useState("")
  const selected =
    jobs.data?.find((j) => j.id === selectedJob) ||
    (!selectedJob ? jobs.data?.[0] : undefined)
  const [stage, setStage] = useState<"policy" | "preview" | "jobs">("policy")
  const save = useMutation({
    mutationFn: async () => {
      if (!ontology.data || !preview.data) throw new Error("请先编译")
      return (
        await apiClient.post<{ id: string }>(base + "/gir-v2/jobs", {
          policy: {
            ontology_id: ontology.data.ontology_id,
            ontology_version: ontology.data.version,
            policy_version: version,
            policies,
          },
          execution_hash: preview.data.execution_hash,
        })
      ).data
    },
    onSuccess: (job) => {
      setSelectedJob(job.id)
      setStage("jobs")
      void jobs.refetch()
    },
  })
  const approve = useMutation({
    mutationFn: async (job: { id: string; execution_hash: string }) =>
      apiClient.post(base + "/gir-v2/jobs/" + encodeURIComponent(job.id) + "/approve", {
        execution_hash: job.execution_hash,
      }),
    onSuccess: () => void jobs.refetch(),
  })
  const execute = useMutation({
    mutationFn: async (job: { id: string; execution_hash: string }) =>
      apiClient.post(
        base + "/gir-v2/jobs/" + encodeURIComponent(job.id) + "/execute",
        { execution_hash: job.execution_hash },
        { timeout: 120000 },
      ),
    onSettled: () => void jobs.refetch(),
  })
  const download = useMutation({
    mutationFn: async (jobId: string) =>
      downloadArtifact(
        base + "/gir-v2/jobs/" + encodeURIComponent(jobId) + "/download",
        `processed-${jobId.slice(0, 8)}.parquet`,
      ),
  })

  const busy =
    preview.isPending ||
    save.isPending ||
    approve.isPending ||
    execute.isPending ||
    download.isPending
  const templateEmpty = isEmptyOps(template)
  const canCompile =
    !!ontology.data &&
    !!version.trim() &&
    conceptIds.length > 0 &&
    !policies.some((p) => isEmptyOps(p)) &&
    !preview.isPending

  return (
    <div className="space-y-5">
      <div className="flex items-center gap-2 border-b pb-3 text-sm">
        <GitBranch size={16} />
        <span>治理策略</span>
        <span className="text-muted-foreground">/ 按概念配置算子，再编译执行计划</span>
      </div>
      <nav aria-label="治理操作阶段" className="grid grid-cols-3 gap-2">
        {(
          [
            {
              id: "policy" as const,
              title: "治理策略",
              hint: `${conceptIds.length} 概念 · ${overrideIds.length} 覆盖`,
            },
            {
              id: "preview" as const,
              title: "检查计划",
              hint: preview.data
                ? preview.data.dag.nodes.length + " 个算子"
                : "尚未编译",
            },
            {
              id: "jobs" as const,
              title: "审批与执行",
              hint: jobs.data ? jobs.data.length + " 个任务" : "加载任务",
            },
          ] as const
        ).map((s) => (
          <button
            key={s.id}
            disabled={busy || (s.id === "preview" && !preview.data)}
            onClick={() => setStage(s.id)}
            className={
              "rounded-lg border p-3 text-left disabled:opacity-50 " +
              (stage === s.id ? "border-foreground bg-muted" : "hover:bg-muted/40")
            }
          >
            <span className="block text-sm font-medium">{s.title}</span>
            <span className="block text-xs text-muted-foreground">{s.hint}</span>
          </button>
        ))}
      </nav>
      {jobs.data?.length ? (
        <div className="flex items-center justify-between gap-2 rounded-md border p-3 text-sm">
          <span>发现已保存的治理任务，可直接继续审批或执行。</span>
          <Button
            variant="outline"
            disabled={busy}
            onClick={() => setStage("jobs")}
          >
            继续已有任务
          </Button>
        </div>
      ) : null}
      {ontology.isError && (
        <ErrorState
          error={ontology.error}
          onRetry={() => void ontology.refetch()}
        />
      )}

      <section hidden={stage !== "policy"} className="rounded-md border p-4 space-y-4">
        <div>
          <h2 className="font-medium">治理策略</h2>
          <p className="text-xs text-muted-foreground">
            策略按<strong>概念</strong>生效（绑定到该概念的已审核字段会套用）。默认模板覆盖全部选中概念；仅差异概念写入覆盖表。
          </p>
        </div>
        {seedNote && (
          <p
            role="status"
            className="rounded-md border border-foreground/20 bg-muted/40 px-3 py-2 text-sm"
          >
            {seedNote}
          </p>
        )}

        <fieldset disabled={preview.isPending || save.isPending} className="space-y-4">
          <div className="rounded-md border p-3 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-medium">默认模板</h3>
                <p className="text-xs text-muted-foreground">
                  应用于全部 {conceptIds.length} 个概念（无覆盖时）。改勾选后，下方预览会同步说明效果。
                </p>
              </div>
              <label className="text-sm text-muted-foreground">
                策略版本{" "}
                <input
                  className="ml-1 w-36 rounded border bg-background p-1.5 text-foreground"
                  value={version}
                  onChange={(e) => {
                    setVersion(e.target.value)
                    bump()
                  }}
                />
              </label>
            </div>
            <OpsEditor value={template} onChange={setTemplateAndBump} />
            {templateEmpty && (
              <p className="text-xs text-destructive">
                默认模板至少开启一项算子（去空格 / 必填 / 遮盖 / 类型转换）
              </p>
            )}
            {!templateEmpty && (
              <div className="space-y-3 rounded-md border bg-muted/30 p-3">
                <div className="flex flex-wrap items-baseline justify-between gap-2">
                  <h4 className="text-sm font-medium">模板会做什么</h4>
                  <span className="text-xs text-muted-foreground">
                    执行顺序与编译器一致
                  </span>
                </div>
                <ol className="space-y-2">
                  {templatePipeline(template).map((step, index) => (
                    <li
                      key={step.kind}
                      className="flex gap-3 rounded border bg-background/60 px-3 py-2 text-sm"
                    >
                      <span className="mt-0.5 inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[11px]">
                        {index + 1}
                      </span>
                      <div className="min-w-0">
                        <div className="font-medium">
                          {step.title}
                          <span className="ml-2 font-mono text-[11px] text-muted-foreground">
                            {step.kind}
                          </span>
                        </div>
                        <p className="text-xs text-muted-foreground">{step.detail}</p>
                      </div>
                    </li>
                  ))}
                </ol>
                {(() => {
                  const sample = templateExample(template)
                  const sampleConcepts = conceptIds
                    .filter((id) => !overrides[id])
                    .slice(0, 5)
                    .map(labelOf)
                  return (
                    <div className="grid gap-3 md:grid-cols-2">
                      <div className="rounded border bg-background/60 p-3 text-sm">
                        <div className="mb-1 text-xs text-muted-foreground">值处理示例</div>
                        <p>
                          {sample.before} → {sample.after}
                        </p>
                        <p className="mt-1 text-xs text-muted-foreground">{sample.note}</p>
                      </div>
                      <div className="rounded border bg-background/60 p-3 text-sm">
                        <div className="mb-1 text-xs text-muted-foreground">
                          将套用到的概念（{conceptIds.length - overrideIds.length} / {conceptIds.length}）
                        </div>
                        {sampleConcepts.length ? (
                          <p className="text-xs leading-relaxed">
                            {sampleConcepts.join("、")}
                            {conceptIds.length - overrideIds.length > sampleConcepts.length
                              ? " 等"
                              : ""}
                          </p>
                        ) : (
                          <p className="text-xs text-muted-foreground">暂无仅用模板的概念</p>
                        )}
                        <p className="mt-2 text-xs text-muted-foreground">
                          绑定到这些概念的已审核字段，都会按上面顺序处理；失败行进隔离，不进合格 Parquet。
                        </p>
                      </div>
                    </div>
                  )
                })()}
              </div>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              aria-label="添加概念"
              className="rounded border bg-background p-2 text-sm"
              value={concept}
              onChange={(e) => setConcept(e.target.value)}
            >
              <option value="">选择概念以纳入策略</option>
              {ontology.data?.concepts.map((c) => (
                <option key={c.concept_id} value={c.concept_id}>
                  {c.label}
                </option>
              ))}
            </select>
            <Button
              disabled={!concept || conceptIds.includes(concept)}
              onClick={() => {
                setConceptIds((ids) => [...ids, concept])
                setConcept("")
                bump()
              }}
            >
              纳入概念
            </Button>
            <span className="text-xs text-muted-foreground">
              新概念将直接套用默认模板
            </span>
          </div>

          <div className="rounded-md border p-3 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h3 className="text-sm font-medium">概念覆盖</h3>
                <p className="text-xs text-muted-foreground">
                  只列出与默认模板不同的概念；需要时可切换查看全部。
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <input
                  className="rounded border bg-background p-1.5 text-sm"
                  placeholder="搜索概念"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => setShowAllConcepts((v) => !v)}
                >
                  {showAllConcepts ? "只看覆盖" : "查看全部概念"}
                </Button>
                {overrideIds.length > 0 && (
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    onClick={() => {
                      setOverrides({})
                      bump()
                    }}
                  >
                    清除全部覆盖
                  </Button>
                )}
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <select
                aria-label="添加覆盖"
                className="rounded border bg-background p-2 text-sm"
                value={overrideConcept}
                onChange={(e) => setOverrideConcept(e.target.value)}
              >
                <option value="">为概念添加覆盖…</option>
                {conceptIds
                  .filter((id) => !overrides[id])
                  .map((id) => (
                    <option key={id} value={id}>
                      {labelOf(id)}
                    </option>
                  ))}
              </select>
              <Button
                variant="outline"
                disabled={!overrideConcept}
                onClick={() => {
                  setOverrides((old) => ({
                    ...old,
                    [overrideConcept]: { ...template },
                  }))
                  setShowAllConcepts(false)
                  setOverrideConcept("")
                  bump()
                }}
              >
                添加覆盖
              </Button>
            </div>

            <div className="overflow-auto max-h-[420px] rounded border">
              <table className="w-full text-left text-sm">
                <thead className="sticky top-0 bg-background text-xs text-muted-foreground">
                  <tr className="border-b">
                    <th className="p-2 font-medium">概念</th>
                    <th className="p-2 font-medium">算子</th>
                    <th className="p-2 font-medium w-28">操作</th>
                  </tr>
                </thead>
                <tbody>
                  {listedIds.length === 0 && (
                    <tr>
                      <td colSpan={3} className="p-4 text-muted-foreground">
                        {showAllConcepts
                          ? "尚未纳入任何概念"
                          : "当前全部概念均使用默认模板，无覆盖项"}
                      </td>
                    </tr>
                  )}
                  {listedIds.map((id) => {
                    const ops = overrides[id] ?? template
                    const isOverride = !!overrides[id]
                    return (
                      <tr key={id} className="border-t align-top">
                        <td className="p-2">
                          <div className="font-medium">{labelOf(id)}</div>
                          <div className="text-xs text-muted-foreground">
                            {isOverride ? "自定义覆盖" : describeOps(template)}
                          </div>
                        </td>
                        <td className="p-2">
                          {isOverride || showAllConcepts ? (
                            <OpsEditor
                              value={ops}
                              onChange={(next) => {
                                if (sameOps(next, template)) {
                                  setOverrides((old) => {
                                    const copy = { ...old }
                                    delete copy[id]
                                    return copy
                                  })
                                } else {
                                  setOverrides((old) => ({ ...old, [id]: next }))
                                }
                                bump()
                              }}
                            />
                          ) : (
                            <span className="text-xs text-muted-foreground">
                              {describeOps(ops)}
                            </span>
                          )}
                        </td>
                        <td className="p-2">
                          <div className="flex flex-col gap-1">
                            {!isOverride && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => {
                                  setOverrides((old) => ({
                                    ...old,
                                    [id]: { ...template },
                                  }))
                                  bump()
                                }}
                              >
                                自定义
                              </Button>
                            )}
                            {isOverride && (
                              <Button
                                variant="ghost"
                                size="sm"
                                onClick={() => {
                                  setOverrides((old) => {
                                    const copy = { ...old }
                                    delete copy[id]
                                    return copy
                                  })
                                  bump()
                                }}
                              >
                                恢复模板
                              </Button>
                            )}
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={() => {
                                setConceptIds((ids) => ids.filter((x) => x !== id))
                                setOverrides((old) => {
                                  const copy = { ...old }
                                  delete copy[id]
                                  return copy
                                })
                                bump()
                              }}
                            >
                              移除
                            </Button>
                          </div>
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <Button disabled={!canCompile} onClick={() => preview.mutate()}>
            {preview.isPending ? "编译中…" : "编译治理计划"}
          </Button>
        </fieldset>
      </section>

      {preview.isError && (
        <ErrorState error={preview.error} onRetry={() => preview.mutate()} />
      )}
      {preview.data && (
        <section hidden={stage !== "preview"} className="rounded-md border p-4 space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="font-medium">
              检查计划 / {preview.data.dag.nodes.length} 个算子
            </h2>
            <span className="flex items-center gap-1 text-xs text-muted-foreground">
              <ShieldCheck size={14} /> 待审批 · 禁止执行
            </span>
          </div>
          <GirV2Dag steps={preview.data.dag.nodes} columns={preview.data.columns} />
          <div className="flex flex-wrap gap-2">
            <Button
              variant="outline"
              disabled={save.isPending}
              onClick={() => setStage("policy")}
            >
              返回修改策略
            </Button>
            <Button disabled={save.isPending} onClick={() => save.mutate()}>
              {save.isPending ? "保存中…" : "确认计划并提交审批"}
            </Button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b text-xs text-muted-foreground">
                <tr>
                  {["节点", "字段", "算子", "依赖", "审核来源"].map((t) => (
                    <th key={t} className="p-2 font-medium">
                      {t}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.data.dag.nodes.map((n) => (
                  <tr key={n.node_id} className="border-b">
                    <td className="p-2">{n.node_id}</td>
                    <td className="p-2">
                      {preview.data?.columns[n.operator.field_id]}
                    </td>
                    <td className="p-2 font-mono text-xs">{n.operator.kind}</td>
                    <td className="p-2">{n.depends_on.join(", ") || "—"}</td>
                    <td className="break-all p-2 font-mono text-xs">{n.review_id}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="break-all text-xs text-muted-foreground">
            执行摘要：{preview.data.execution_hash}
          </p>
        </section>
      )}
      {save.isError && (
        <ErrorState error={save.error} onRetry={() => save.mutate()} />
      )}

      <section hidden={stage !== "jobs"} className="rounded-md border p-4 space-y-3">
        <h2 className="font-medium">审批与执行</h2>
        {jobs.isError && (
          <ErrorState error={jobs.error} onRetry={() => void jobs.refetch()} />
        )}
        <select
          aria-label="治理任务"
          className="w-full rounded border bg-background p-2 text-sm"
          value={selected?.id ?? ""}
          disabled={approve.isPending || execute.isPending}
          onChange={(e) => {
            setSelectedJob(e.target.value)
            approve.reset()
            execute.reset()
          }}
        >
          <option value="">选择已保存任务</option>
          {jobs.data?.map((j) => (
            <option key={j.id} value={j.id}>
              {(
                {
                  approved: "已审批",
                  review_required: "待审批",
                  running: "执行中",
                  validated: "已完成",
                  failed: "失败",
                } as Record<string, string>
              )[j.status] ?? j.status}{" "}
              · {j.id}
            </option>
          ))}
        </select>
        {!selected && (
          <p className="text-sm text-muted-foreground">
            请选择已有任务，或返回治理策略创建新任务。
          </p>
        )}
        {selected && (
          <>
            <div className="rounded-md border p-3 text-sm">
              <strong>当前任务：</strong>
              {(
                {
                  review_required: "待审批，请确认计划",
                  approved: "已审批，可执行治理",
                  running: "执行中，请刷新状态",
                  validated: "已完成，可注册数据资产",
                  failed: "执行失败，请检查错误并创建新任务",
                } as Record<string, string>
              )[selected.status] ?? selected.status}
            </div>
            <GirV2Dag
              steps={selected.preview.dag.nodes}
              columns={selected.preview.columns}
            />
            <p className="break-all text-xs">执行摘要：{selected.execution_hash}</p>
            <Button
              disabled={
                selected.status !== "review_required" ||
                approve.isPending ||
                execute.isPending
              }
              onClick={() => {
                if (window.confirm("确认审批当前保存的治理计划？"))
                  approve.mutate(selected)
              }}
            >
              确认审批
            </Button>
            <Button
              disabled={
                selected.status !== "approved" ||
                execute.isPending ||
                approve.isPending
              }
              onClick={() => {
                if (window.confirm("确认执行已审批治理计划？"))
                  execute.mutate(selected)
              }}
            >
              {execute.isPending ? "执行中…" : "执行治理（管理员）"}
            </Button>
            <Button variant="outline" onClick={() => void jobs.refetch()}>
              刷新状态
            </Button>
            {selected.status === "validated" && (
              <>
                <GirV2Result base={base} jobId={selected.id} />
                <div className="flex flex-wrap gap-2">
                  <Button
                    disabled={download.isPending}
                    onClick={() => download.mutate(selected.id)}
                  >
                    {download.isPending ? "下载中…" : "下载合格 Parquet"}
                  </Button>
                  <Link
                    to="/exports"
                    state={{ jobId: selected.id }}
                    className="inline-flex rounded-md bg-foreground px-4 py-2 text-sm text-background"
                  >
                    前往数据资产中心注册产物 →
                  </Link>
                </div>
                {download.isError && (
                  <p role="alert" className="text-sm text-destructive">
                    {download.error.message}
                  </p>
                )}
              </>
            )}
          </>
        )}
        {execute.isError && (
          <p role="alert" className="text-sm text-destructive">
            {execute.error.message}
          </p>
        )}
        {approve.isError && (
          <p role="alert" className="text-sm text-destructive">
            {approve.error.message}
          </p>
        )}
      </section>
    </div>
  )
}

export function GirV2Page() {
  return (
    <WorkspaceLayout
      hideHeading
      title="治理生产"
      description="治理策略驱动的计划编译、审批与执行"
    >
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

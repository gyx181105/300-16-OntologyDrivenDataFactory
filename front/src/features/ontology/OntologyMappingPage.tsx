import { useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import type { ColumnDef } from "@tanstack/react-table"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { DataTable } from "@/components/data-table/DataTable"
import { LoadingState } from "@/components/common/LoadingState"
import { ErrorState } from "@/components/common/ErrorState"
import { Button } from "@/components/ui/button"
import { apiClient } from "@/api/client"

type DraftConcept = {
  concept_id: string
  label: string
  description: string
}
type DraftMapping = {
  field_id: string
  concept_id: string | null
  business_name?: string
  description: string
}
type DraftRelation = {
  subject: string
  predicate: string
  object: string
}
type DraftRule = { concept_id: string; description: string }

type DraftField = {
  field_id: string
  name: string
  physical_type: string
  examples?: (string | number | boolean)[]
}

type DraftResult = {
  sampled_rows: number
  total_rows: number
  fields: DraftField[]
  draft: {
    concepts: DraftConcept[]
    mappings: DraftMapping[]
    relations: DraftRelation[]
    rules: DraftRule[]
  }
  reviews?: Record<string, "pending" | "confirmed" | "rejected">
  business_names?: Record<string, string>
}

type SavedDraft = {
  updated_at: string | null
  stale: boolean
  status: string
  result: DraftResult
}

type MappingRow = {
  field_id: string
  name: string
  physical_type: string
  business_name: string
  concept_id: string | null
  concept_label: string
  review: "pending" | "confirmed" | "rejected" | "—"
  description: string
  examples: string
}

const REVIEW_LABEL: Record<string, string> = {
  pending: "待审核",
  confirmed: "已确认",
  rejected: "已拒绝",
  "—": "—",
}

const columns: ColumnDef<MappingRow>[] = [
  { accessorKey: "name", header: "字段" },
  { accessorKey: "business_name", header: "业务名" },
  {
    id: "concept",
    header: "概念",
    accessorFn: (r) => r.concept_label || r.concept_id || "",
    cell: ({ row }) => {
      const r = row.original
      if (!r.concept_id) return <span className="text-muted-foreground">未映射</span>
      return (
        <span className="block truncate" title={r.concept_id}>
          {r.concept_label}
          <span className="ml-1 text-xs text-muted-foreground">{r.concept_id}</span>
        </span>
      )
    },
  },
  {
    accessorKey: "review",
    header: "审核",
    cell: ({ row }) => REVIEW_LABEL[row.original.review] ?? row.original.review,
  },
]

function MappingView({
  projectId,
  datasetId,
}: {
  projectId: string
  datasetId: string
}) {
  const [selected, setSelected] = useState<string>("")
  const [tab, setTab] = useState<"mapping" | "concepts">("mapping")

  const draft = useQuery({
    queryKey: ["table-ontology-draft", projectId, datasetId],
    queryFn: async () => {
      try {
        return (
          await apiClient.get<SavedDraft>(
            "/projects/" +
              encodeURIComponent(projectId) +
              "/datasets/" +
              encodeURIComponent(datasetId) +
              "/table-ontology/draft",
          )
        ).data
      } catch (error: unknown) {
        const status =
          (error as { status?: number; response?: { status?: number } })
            ?.status ??
          (error as { response?: { status?: number } })?.response?.status
        if (status === 404) return null
        throw error
      }
    },
  })

  const rows = useMemo(() => {
    const saved = draft.data
    if (!saved?.result) return [] as MappingRow[]
    const result = saved.result
    const concepts = new Map(
      result.draft.concepts.map((c) => [c.concept_id, c]),
    )
    const mappingById = new Map(
      result.draft.mappings.map((m) => [m.field_id, m]),
    )
    const reviews = result.reviews ?? {}
    const businessNames = result.business_names ?? {}

    return result.fields.map((f) => {
      const m = mappingById.get(f.field_id)
      const conceptId = m?.concept_id ?? null
      const concept = conceptId ? concepts.get(conceptId) : undefined
      const review = reviews[f.field_id] ?? "—"
      return {
        field_id: f.field_id,
        name: f.name,
        physical_type: f.physical_type,
        business_name:
          businessNames[f.field_id]?.trim() ||
          m?.business_name?.trim() ||
          "—",
        concept_id: conceptId,
        concept_label: concept?.label ?? "",
        review,
        description: m?.description?.trim() || concept?.description?.trim() || "",
        examples: (f.examples ?? []).slice(0, 5).map(String).join(" · ") || "—",
      } satisfies MappingRow
    })
  }, [draft.data])

  const selectedRow = rows.find((r) => r.field_id === selected) ?? null
  const concepts = draft.data?.result.draft.concepts ?? []
  const relations = draft.data?.result.draft.relations ?? []
  const rules = draft.data?.result.draft.rules ?? []

  const mapped = rows.filter((r) => r.concept_id).length
  const confirmed = rows.filter((r) => r.review === "confirmed").length

  if (draft.isPending) return <LoadingState label="读取整表本体草案" />
  if (draft.isError)
    return <ErrorState error={draft.error} onRetry={() => void draft.refetch()} />
  if (!draft.data?.result) {
    return (
      <section className="space-y-3 rounded-lg border p-5">
        <p className="text-sm">尚无整表本体草案，无法展示字段映射。</p>
        <p className="text-xs text-muted-foreground">
          请先在「识别与审核」用 LLM 生成并保存草案。
        </p>
        <Button asChild>
          <Link to="/cognitive-v2">去识别与审核</Link>
        </Button>
      </section>
    )
  }

  const stale = draft.data.stale

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="text-sm text-muted-foreground">
          LLM 整表草案
          {draft.data.updated_at
            ? ` · 更新于 ${new Date(draft.data.updated_at).toLocaleString()}`
            : ""}
          {stale ? " · 数据已变更，草案可能过期" : ""}
          {" · "}
          样本 {draft.data.result.sampled_rows.toLocaleString()} 行
        </p>
        <div className="flex flex-wrap gap-2">
          <Button variant="outline" size="sm" onClick={() => void draft.refetch()}>
            刷新
          </Button>
          <Button asChild size="sm">
            <Link to="/cognitive-v2">去编辑草案</Link>
          </Button>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          ["字段", rows.length],
          ["已映射", mapped],
          ["已确认", confirmed],
          ["概念", concepts.length],
        ].map(([k, v]) => (
          <div key={String(k)} className="rounded-md border p-3">
            <p className="text-xs text-muted-foreground">{k}</p>
            <p className="text-xl font-semibold tabular-nums">{v}</p>
          </div>
        ))}
      </div>

      <div className="flex gap-2">
        <Button
          variant={tab === "mapping" ? "default" : "outline"}
          size="sm"
          onClick={() => setTab("mapping")}
        >
          字段映射
        </Button>
        <Button
          variant={tab === "concepts" ? "default" : "outline"}
          size="sm"
          onClick={() => setTab("concepts")}
        >
          概念目录
        </Button>
      </div>

      {tab === "concepts" ? (
        <div className="space-y-2">
          <p className="text-xs text-muted-foreground">
            关系 {relations.length} · 规则 {rules.length}
          </p>
          <div className="overflow-auto rounded border">
            <table className="w-full text-sm">
              <thead className="border-b bg-muted/40 text-left text-xs text-muted-foreground">
                <tr>
                  <th className="px-3 py-2">概念</th>
                  <th className="px-3 py-2">ID</th>
                  <th className="px-3 py-2">说明</th>
                </tr>
              </thead>
              <tbody>
                {concepts.map((c) => (
                  <tr key={c.concept_id} className="border-b last:border-0">
                    <td className="px-3 py-2 font-medium">{c.label}</td>
                    <td className="px-3 py-2 font-mono text-xs text-muted-foreground">
                      {c.concept_id}
                    </td>
                    <td className="px-3 py-2 text-muted-foreground">
                      {c.description || "—"}
                    </td>
                  </tr>
                ))}
                {!concepts.length && (
                  <tr>
                    <td className="px-3 py-4 text-muted-foreground" colSpan={3}>
                      草案中尚无概念
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_300px]">
          <DataTable
            data={rows}
            columns={columns}
            getRowId={(r) => r.field_id}
            onSelect={(r) => setSelected(r.field_id)}
          />
          <aside className="space-y-3 rounded border p-4 text-sm">
            {!selectedRow ? (
              <p className="text-muted-foreground">选择字段查看映射详情</p>
            ) : (
              <>
                <h2 className="break-all font-semibold">{selectedRow.name}</h2>
                <p className="text-xs text-muted-foreground">
                  {selectedRow.physical_type} · {selectedRow.field_id}
                </p>
                <p>
                  业务名：
                  <span className="font-medium">{selectedRow.business_name}</span>
                </p>
                <p>
                  概念：
                  {selectedRow.concept_id ? (
                    <span className="font-medium">
                      {selectedRow.concept_label || selectedRow.concept_id}
                    </span>
                  ) : (
                    <span className="text-muted-foreground">未映射</span>
                  )}
                </p>
                {selectedRow.concept_id && (
                  <p className="break-all text-xs text-muted-foreground">
                    {selectedRow.concept_id}
                  </p>
                )}
                <p>
                  审核：
                  {REVIEW_LABEL[selectedRow.review] ?? selectedRow.review}
                </p>
                {selectedRow.description && (
                  <p className="text-muted-foreground">{selectedRow.description}</p>
                )}
                <p className="text-xs text-muted-foreground">
                  样例：{selectedRow.examples}
                </p>
                {selectedRow.concept_id && (
                  <div className="space-y-1 border-t pt-3 text-xs">
                    <p className="font-medium">相关规则</p>
                    {rules
                      .filter((r) => r.concept_id === selectedRow.concept_id)
                      .map((r, i) => (
                        <p key={i} className="text-muted-foreground">
                          {r.description}
                        </p>
                      ))}
                    {!rules.some(
                      (r) => r.concept_id === selectedRow.concept_id,
                    ) && <p className="text-muted-foreground">无</p>}
                    <p className="pt-2 font-medium">相关关系</p>
                    {relations
                      .filter(
                        (r) =>
                          r.subject === selectedRow.concept_id ||
                          r.object === selectedRow.concept_id,
                      )
                      .map((r, i) => (
                        <p key={i} className="break-all text-muted-foreground">
                          {r.subject} —{r.predicate}→ {r.object}
                        </p>
                      ))}
                    {!relations.some(
                      (r) =>
                        r.subject === selectedRow.concept_id ||
                        r.object === selectedRow.concept_id,
                    ) && <p className="text-muted-foreground">无</p>}
                  </div>
                )}
              </>
            )}
          </aside>
        </div>
      )}
    </div>
  )
}

export function OntologyMappingPage() {
  return (
    <WorkspaceLayout
      title="本体映射"
      description="查看 LLM 整表本体草案中的字段→概念映射"
    >
      <DatasetSelector>
        {(projectId, datasetId) => (
          <MappingView
            key={projectId + ":" + datasetId}
            projectId={projectId}
            datasetId={datasetId}
          />
        )}
      </DatasetSelector>
    </WorkspaceLayout>
  )
}

import { useEffect, useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import { ApiError } from "@/api/errors"
import { probeSystemModel, updateSystemModels, type ModelProbeResult } from "@/api/system"
import { useSystemModels } from "@/hooks/use-system"
import type {
  ModelProvider,
  ModelSlotConfig,
  ModelSlotName,
  ModelsUpdatePayload,
} from "@/types/models"

const SLOT_LABELS: Record<ModelSlotName, string> = {
  embedding: "向量嵌入",
  reranker: "精排",
  semantic_llm: "语义推理",
  expert_llm: "专家推理",
}

const PROVIDER_OPTIONS: Record<ModelSlotName, ModelProvider[]> = {
  embedding: ["ollama", "openai", "vllm", "llama_cpp", "local", "siliconflow"],
  reranker: ["local", "siliconflow"],
  semantic_llm: ["openai", "ollama", "vllm", "llama_cpp", "deepseek", "dashscope", "siliconflow"],
  expert_llm: ["openai", "ollama", "vllm", "llama_cpp", "deepseek", "dashscope", "siliconflow"],
}

const LOCAL_HTTP: ModelProvider[] = ["ollama", "vllm", "llama_cpp"]
const CLOUD_KEY: ModelProvider[] = ["openai", "siliconflow", "dashscope", "deepseek"]

function needsKeyFor(provider: ModelProvider) {
  return CLOUD_KEY.includes(provider)
}

function needsBaseUrl(provider: ModelProvider) {
  return LOCAL_HTTP.includes(provider)
}

function presetFor(slot: ModelSlotName, provider: ModelProvider) {
  if (slot === "reranker") {
    return { model: "BAAI/bge-reranker-v2-m3", dimension: undefined, base_url: "" }
  }
  if (provider === "ollama") {
    if (slot === "embedding") {
      return { model: "bge-m3", dimension: 1024, base_url: "http://127.0.0.1:11434" }
    }
    return { model: "qwen2.5:7b", dimension: undefined, base_url: "http://127.0.0.1:11434/v1" }
  }
  if (provider === "vllm") {
    return {
      model: slot === "embedding" ? "BAAI/bge-m3" : "Qwen/Qwen2.5-7B-Instruct",
      dimension: slot === "embedding" ? 1024 : undefined,
      base_url: "http://127.0.0.1:8000/v1",
    }
  }
  if (provider === "llama_cpp") {
    return {
      model: slot === "embedding" ? "text-embedding" : "local-model",
      dimension: slot === "embedding" ? 1024 : undefined,
      base_url: "http://127.0.0.1:8080/v1",
    }
  }
  if (provider === "openai") {
    return {
      model: slot === "embedding" ? "text-embedding-3-small" : "gpt-4o-mini",
      dimension: slot === "embedding" ? 1536 : undefined,
      base_url: "",
    }
  }
  if (provider === "local") {
    return { model: "BAAI/bge-m3", dimension: 1024, base_url: "" }
  }
  if (provider === "siliconflow") {
    return {
      model: slot === "embedding" ? "BAAI/bge-m3" : "deepseek-ai/DeepSeek-V3",
      dimension: slot === "embedding" ? 1024 : undefined,
      base_url: "",
    }
  }
  if (provider === "deepseek") {
    return { model: "deepseek-chat", dimension: undefined, base_url: "" }
  }
  if (provider === "dashscope") {
    return { model: "qwen-plus", dimension: undefined, base_url: "" }
  }
  return { model: "", dimension: undefined, base_url: "" }
}

type DraftSlot = {
  provider: ModelProvider
  model: string
  dimension: string
  base_url: string
  api_key: string
}

type ProbeState =
  | { status: "idle" }
  | { status: "loading" }
  | { status: "done"; result: ModelProbeResult }
  | { status: "failed"; message: string }

function toDraft(slot: ModelSlotConfig): DraftSlot {
  return {
    provider: (slot.provider as ModelProvider) || "deepseek",
    model: slot.model,
    dimension: slot.dimension != null ? String(slot.dimension) : "1024",
    base_url: slot.base_url ?? "",
    api_key: "",
  }
}

function SlotEditor({
  slotKey,
  draft,
  configured,
  requiresKey,
  probe,
  onChange,
  onProbe,
}: {
  slotKey: ModelSlotName
  draft: DraftSlot
  configured: boolean
  requiresKey: boolean
  probe: ProbeState
  onChange: (next: DraftSlot) => void
  onProbe: () => void
}) {
  const needsKey = needsKeyFor(draft.provider)
  const showBaseUrl = needsBaseUrl(draft.provider)
  const showOptionalKey = LOCAL_HTTP.includes(draft.provider)
  const isEmbedding = slotKey === "embedding"

  return (
    <article className="rounded-md border bg-card p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-sm font-medium">{SLOT_LABELS[slotKey]}</h2>
        <Button size="sm" variant="outline" disabled={probe.status === "loading"} onClick={onProbe}>
          {probe.status === "loading" ? "测试中…" : "连接测试"}
        </Button>
      </div>

      <div className="mt-3 grid gap-3 sm:grid-cols-2">
        <label className="block text-xs text-muted-foreground">
          Provider
          <select
            className="mt-1 w-full rounded-md border bg-background px-2 py-2 text-sm text-foreground"
            value={draft.provider}
            onChange={(e) => {
              const provider = e.target.value as ModelProvider
              const preset = presetFor(slotKey, provider)
              onChange({
                ...draft,
                provider,
                model: preset.model || draft.model,
                dimension:
                  preset.dimension != null ? String(preset.dimension) : draft.dimension,
                base_url: preset.base_url,
                api_key: needsKeyFor(provider) ? draft.api_key : "",
              })
            }}
          >
            {PROVIDER_OPTIONS[slotKey].map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </select>
        </label>

        <label className="block text-xs text-muted-foreground">
          模型名
          <input
            className="mt-1 w-full rounded-md border bg-background px-2 py-2 font-mono text-sm text-foreground"
            value={draft.model}
            onChange={(e) => onChange({ ...draft, model: e.target.value })}
          />
        </label>

        {isEmbedding && (
          <label className="block text-xs text-muted-foreground">
            维度
            <input
              type="number"
              min={1}
              className="mt-1 w-full rounded-md border bg-background px-2 py-2 font-mono text-sm text-foreground"
              value={draft.dimension}
              onChange={(e) => onChange({ ...draft, dimension: e.target.value })}
            />
          </label>
        )}

        {showBaseUrl && (
          <label className="block text-xs text-muted-foreground sm:col-span-2">
            Base URL（仅本机）
            <input
              className="mt-1 w-full rounded-md border bg-background px-2 py-2 font-mono text-sm text-foreground"
              value={draft.base_url}
              onChange={(e) => onChange({ ...draft, base_url: e.target.value })}
              placeholder={
                draft.provider === "ollama"
                  ? "http://127.0.0.1:11434"
                  : draft.provider === "vllm"
                    ? "http://127.0.0.1:8000/v1"
                    : "http://127.0.0.1:8080/v1"
              }
            />
          </label>
        )}

        {(needsKey || showOptionalKey) && (
          <label className="block text-xs text-muted-foreground sm:col-span-2">
            API Key{showOptionalKey ? "（可选）" : ""}
            <input
              type="password"
              autoComplete="off"
              className="mt-1 w-full rounded-md border bg-background px-2 py-2 font-mono text-sm text-foreground"
              value={draft.api_key}
              onChange={(e) => onChange({ ...draft, api_key: e.target.value })}
              placeholder={configured ? "已配置（留空保留，输入则覆盖）" : "在此输入密钥，不写 .env"}
            />
            <span className="mt-1 block text-[11px]">
              {configured
                ? "密钥已保存于后端 secrets，不会回显。"
                : requiresKey
                  ? "尚未配置密钥。"
                  : "本机服务通常可不填。"}
            </span>
          </label>
        )}
      </div>

      {probe.status === "done" && (
        <p
          role="status"
          className={
            probe.result.ok
              ? "mt-3 text-xs text-emerald-600 dark:text-emerald-400"
              : "mt-3 text-xs text-destructive"
          }
        >
          {probe.result.ok ? "可达" : "失败"} · {probe.result.latency_ms} ms · {probe.result.message}
        </p>
      )}
      {probe.status === "failed" && (
        <p role="alert" className="mt-3 text-xs text-destructive">
          {probe.message}
        </p>
      )}
    </article>
  )
}

export function ModelSettingsPage() {
  const models = useSystemModels()
  const [drafts, setDrafts] = useState<Record<ModelSlotName, DraftSlot> | null>(null)
  const [externalApi, setExternalApi] = useState(false)
  const [localInference, setLocalInference] = useState(true)
  const [probes, setProbes] = useState<Partial<Record<ModelSlotName, ProbeState>>>({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState("")
  const [error, setError] = useState("")

  useEffect(() => {
    if (!models.data) return
    setDrafts({
      embedding: toDraft(models.data.embedding),
      reranker: toDraft(models.data.reranker),
      semantic_llm: toDraft(models.data.semantic_llm),
      expert_llm: toDraft(models.data.expert_llm),
    })
    setExternalApi(models.data.security.external_api_enabled)
    setLocalInference(models.data.local_inference.enabled)
  }, [models.data])

  const configured = useMemo(
    () => ({
      embedding: Boolean(models.data?.embedding.api_key_configured),
      reranker: Boolean(models.data?.reranker.api_key_configured),
      semantic_llm: Boolean(models.data?.semantic_llm.api_key_configured),
      expert_llm: Boolean(models.data?.expert_llm.api_key_configured),
    }),
    [models.data]
  )

  async function runProbe(slot: ModelSlotName) {
    if (!drafts) return
    setProbes((prev) => ({ ...prev, [slot]: { status: "loading" } }))
    try {
      const draft = drafts[slot]
      const result = await probeSystemModel(slot, {
        provider: draft.provider,
        model: draft.model,
        base_url: draft.base_url,
        api_key: draft.api_key,
      })
      setProbes((prev) => ({ ...prev, [slot]: { status: "done", result } }))
    } catch (err) {
      setProbes((prev) => ({
        ...prev,
        [slot]: {
          status: "failed",
          message: err instanceof ApiError ? err.message : "连接测试失败",
        },
      }))
    }
  }

  async function save() {
    if (!drafts) return
    setSaving(true)
    setError("")
    setMessage("")
    try {
      const payload: ModelsUpdatePayload = {
        local_inference: { enabled: localInference },
        security: {
          external_api_enabled: externalApi,
          synthetic_benchmark_allowed: true,
        },
      }

      for (const slot of Object.keys(drafts) as ModelSlotName[]) {
        const d = drafts[slot]
        const body: NonNullable<ModelsUpdatePayload[typeof slot]> = {
          provider: d.provider,
          model: d.model.trim(),
        }
        if (!body.model) throw new ApiError(`${SLOT_LABELS[slot]} 模型名不能为空`, 422)

        if (slot === "embedding") {
          const dim = Number(d.dimension)
          if (!Number.isFinite(dim) || dim < 1) {
            throw new ApiError("embedding 维度无效", 422)
          }
          body.dimension = dim
        }

        if (needsBaseUrl(d.provider)) {
          const fallback =
            d.provider === "ollama"
              ? slot === "embedding"
                ? "http://127.0.0.1:11434"
                : "http://127.0.0.1:11434/v1"
              : d.provider === "vllm"
                ? "http://127.0.0.1:8000/v1"
                : "http://127.0.0.1:8080/v1"
          body.base_url = d.base_url.trim() || fallback
        } else {
          body.base_url = null
        }

        if ((needsKeyFor(d.provider) || LOCAL_HTTP.includes(d.provider)) && d.api_key.trim()) {
          body.api_key = d.api_key.trim()
        }

        payload[slot] = body
      }

      await updateSystemModels(payload)
      setMessage("已保存到后端 secrets（不依赖 .env）")
      setDrafts((prev) =>
        prev
          ? {
              embedding: { ...prev.embedding, api_key: "" },
              reranker: { ...prev.reranker, api_key: "" },
              semantic_llm: { ...prev.semantic_llm, api_key: "" },
              expert_llm: { ...prev.expert_llm, api_key: "" },
            }
          : prev
      )
      await models.refetch()
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "保存失败")
    } finally {
      setSaving(false)
    }
  }

  return (
    <WorkspaceLayout
      title="模型设置"
      description="选择 Provider / 模型并写入密钥；持久化到 back/data/secrets，不写 .env"
      actions={
        <Button asChild variant="outline" size="sm">
          <Link to="/settings">返回系统设置</Link>
        </Button>
      }
    >
      {models.isPending && <LoadingState label="读取模型配置" />}
      {models.isError && <ErrorState error={models.error} onRetry={() => void models.refetch()} />}

      {drafts && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-4 rounded-md border p-4 text-sm">
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={externalApi}
                onChange={(e) => setExternalApi(e.target.checked)}
              />
              允许外部 API（DeepSeek 等）
            </label>
            <label className="flex items-center gap-2">
              <input
                type="checkbox"
                checked={localInference}
                onChange={(e) => setLocalInference(e.target.checked)}
              />
              允许本地推理（FlagEmbedding）
            </label>
          </div>

          <div className="grid gap-3 lg:grid-cols-2">
            {(Object.keys(drafts) as ModelSlotName[]).map((slot) => (
              <SlotEditor
                key={slot}
                slotKey={slot}
                draft={drafts[slot]}
                configured={configured[slot]}
                requiresKey={Boolean(models.data?.[slot].requires_api_key)}
                probe={probes[slot] ?? { status: "idle" }}
                onChange={(next) => setDrafts((prev) => (prev ? { ...prev, [slot]: next } : prev))}
                onProbe={() => void runProbe(slot)}
              />
            ))}
          </div>

          <div className="flex flex-wrap items-center gap-3">
            <Button disabled={saving} onClick={() => void save()}>
              {saving ? "保存中…" : "保存模型设置"}
            </Button>
            {message && <span className="text-xs text-emerald-600 dark:text-emerald-400">{message}</span>}
            {error && (
              <span role="alert" className="text-xs text-destructive">
                {error}
              </span>
            )}
          </div>
        </div>
      )}
    </WorkspaceLayout>
  )
}

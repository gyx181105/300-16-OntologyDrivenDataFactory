import { Link } from "react-router-dom"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { Button } from "@/components/ui/button"
import { modelsConfig } from "@/config/models"
import { useSystemModels } from "@/hooks/use-system"

const SLOT_META = [
  { key: "embedding" as const, label: modelsConfig.embedding.label },
  { key: "reranker" as const, label: modelsConfig.reranker.label },
  { key: "semantic_llm" as const, label: modelsConfig.semanticLlm.label },
  { key: "expert_llm" as const, label: modelsConfig.expertLlm.label },
]

export function SettingsPage() {
  const models = useSystemModels()
  const data = models.data

  return (
    <WorkspaceLayout title="系统设置" description="工作区系统配置与模型服务入口">
      <div className="space-y-4">
        <article className="rounded-md border bg-card p-5">
          <h2 className="text-sm font-medium">模型设置</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            选择 Embedding / Rerank / LLM 的 Provider 与模型，并直接填写 API Key（写入后端
            secrets，不依赖 .env）。
          </p>
          <div className="mt-4 flex flex-wrap gap-2">
            <Button asChild>
              <Link to="/settings/models">打开模型设置</Link>
            </Button>
            <Button asChild variant="outline">
              <Link to="/settings/llm-usage">Token 用量统计</Link>
            </Button>
          </div>
        </article>

        {models.isPending && <LoadingState label="读取模型配置" />}
        {models.isError && (
          <ErrorState error={models.error} onRetry={() => void models.refetch()} />
        )}
        {data && (
          <div className="grid gap-3 sm:grid-cols-2">
            {SLOT_META.map((meta) => {
              const slot = data[meta.key]
              return (
                <div key={meta.key} className="rounded-md border p-4 text-sm">
                  <div className="flex justify-between gap-2">
                    <span className="font-medium">{meta.label}</span>
                    <span className="font-mono text-xs text-muted-foreground">
                      {slot.provider}
                    </span>
                  </div>
                  <p className="mt-2 font-mono text-xs">{slot.model}</p>
                  {slot.requires_api_key && (
                    <p className="mt-2 text-xs text-muted-foreground">
                      密钥 {slot.api_key_configured ? "已配置" : "未配置"}
                    </p>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </div>
    </WorkspaceLayout>
  )
}

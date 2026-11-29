import type { PlanPreview } from "@/types/gir"
export function ReviewGate({preview}:{preview:PlanPreview}){
 return <section className="space-y-2 rounded border p-3 text-sm"><h2 className="font-medium">人工审核 · 待审批</h2><p className="break-all text-xs">计划 SHA-256：{preview.plan_hash}</p><p className="break-all text-xs">输入 SHA-256：{preview.input_hash}</p><p className="text-muted-foreground">当前仅生成计划摘要。可信审核身份与持久化审批尚未接入，禁止执行。</p><button disabled className="rounded border px-3 py-2 opacity-50">审批并锁定（未开放）</button></section>
}

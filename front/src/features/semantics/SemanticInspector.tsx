import type { SemanticResult } from "@/types/semantic"
import { ConfidenceScore } from "@/components/common/ConfidenceScore"
export function SemanticInspector({field}:{field:SemanticResult|null}) {
  if (!field) return <p className="text-sm text-muted-foreground">选择字段查看识别证据。</p>
  return <div className="space-y-3 text-sm"><h2 className="break-all font-semibold">{field.name}</h2><p>语义类型：{field.kind}</p><p>USTS：{field.type_system_version}</p><p>判定原因：{field.reason}</p><p>{field.review_required?"需要人工审核":"无需审核"}</p><h3 className="font-medium">候选类型与证据</h3>{field.candidates.map(c=><div key={c.kind} className="space-y-2 rounded border p-2"><div className="flex flex-wrap justify-between gap-1"><span>{c.kind}</span><ConfidenceScore score={c.score}/></div>{Object.entries(c.evidence).map(([k,v])=><div key={k} className="flex justify-between text-xs"><span>{k}</span><span>{v.toFixed(3)}</span></div>)}</div>)}{!field.candidates.length&&<p>无匹配候选</p>}</div>
}

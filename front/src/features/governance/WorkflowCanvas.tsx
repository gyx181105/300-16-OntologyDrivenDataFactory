import type { GIRPlan } from "@/types/gir"
export function WorkflowCanvas({plan}:{plan:GIRPlan}){
 return <div className="space-y-2 rounded border p-3"><p className="text-sm font-medium">治理流程（逻辑视图）</p><div className="flex flex-wrap items-center gap-2 text-xs">{["输入快照","标准化","质量校验","人工审批后执行","结果与隔离"].map((label,i)=><div key={label} className="flex items-center gap-2">{i>0&&<span aria-hidden="true">→</span>}<span className="rounded border px-3 py-2">{label}</span></div>)}</div><p className="text-xs text-muted-foreground">{plan.rules.length} 条显式规则；此图不代表已经执行。</p></div>
}

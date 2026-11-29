export function ConfidenceScore({score}: {score: number | undefined}) {
  if (score === undefined || !Number.isFinite(score)) return <span>—</span>
  const value = Math.max(0,Math.min(1,score))
  return <span className="inline-flex items-center gap-2 tabular-nums" title="启发式匹配分数，非校准概率"><span aria-hidden="true" className="h-1.5 w-12 rounded bg-muted"><span className="block h-full rounded bg-brand" style={{width:value*100+"%"}} /></span>{value.toFixed(3)}</span>
}

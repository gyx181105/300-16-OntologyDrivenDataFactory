import type { FieldProfile } from "@/types/metadata"
export function FieldProfilePanel({ field }: { field: FieldProfile | null }) {
  if (!field) return <p className="text-sm text-muted-foreground">选择字段查看样本统计。</p>
  const s = field.statistics
  return <div className="space-y-4 text-sm"><h2 className="break-all font-semibold">{field.name}</h2><p>推断类型：{field.inferred_type}</p><p>类型置信度：{(field.type_confidence * 100).toFixed(1)}%</p><div><p>缺失率：{s.sample_count ? (s.null_ratio * 100).toFixed(1) + "%" : "无样本"}</p><div className="mt-2 h-2 rounded bg-muted"><div className="h-2 rounded bg-brand" style={{ width: s.null_ratio * 100 + "%" }} /></div></div><dl className="space-y-2">{[["样本数", s.sample_count], ["缺失数", s.null_count], ["非缺失不同值数", s.distinct_count], ["最短长度", s.min_length], ["最长长度", s.max_length], ["数值均值", s.numeric_mean]].map(([label,value]) => <div key={label} className="flex justify-between gap-2"><dt className="text-muted-foreground">{label}</dt><dd>{value ?? "—"}</dd></div>)}</dl><h3 className="font-medium">模式检测</h3>{Object.entries(field.patterns).map(([name,score]) => <p key={name} className="break-all">{name}: {score.toFixed(3)}</p>)}</div>
}

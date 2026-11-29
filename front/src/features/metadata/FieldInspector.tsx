import type { FieldMetadata } from "@/types/metadata"
export function FieldInspector({ field }: { field: FieldMetadata | null }) {
  if (!field) return <p className="text-sm text-muted-foreground">选择字段查看属性。</p>
  return <div className="space-y-3 text-sm"><h2 className="break-all font-semibold">{field.physical_name}</h2>{[["字段 ID", field.id], ["序号", field.ordinal + 1], ["物理类型", field.physical_type], ["允许空值", field.nullable === null ? "未知" : field.nullable ? "是" : "否"], ["描述", field.description ?? "—"]].map(([label,value]) => <div key={label}><p className="text-xs text-muted-foreground">{label}</p><p className="break-all">{value}</p></div>)}</div>
}

import type { AssetSchemaField } from "./types"

export function AssetSchemaTable({
  fields,
}: {
  fields: AssetSchemaField[]
}) {
  if (!fields.length) {
    return (
      <p className="text-sm text-muted-foreground">暂无字段结构</p>
    )
  }

  return (
    <table className="w-full text-left text-sm">
      <thead>
        <tr className="text-xs text-muted-foreground">
          <th className="py-2 pr-3 font-normal">字段</th>
          <th className="py-2 pr-3 font-normal">类型</th>
          <th className="py-2 font-normal">可空</th>
        </tr>
      </thead>
      <tbody>
        {fields.map((f) => (
          <tr key={f.name} className="border-t">
            <td className="py-1.5 pr-3">{f.name}</td>
            <td className="py-1.5 pr-3 text-muted-foreground">{f.type}</td>
            <td className="py-1.5 text-muted-foreground">
              {f.nullable ? "是" : "否"}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

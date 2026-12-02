import { useMemo, useState } from "react"
import { Link } from "react-router-dom"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table"
import { createRulePack, deleteRulePack, listRulePacks } from "./store"
import type { RulePack } from "./types"

function formatTime(iso: string) {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return d.toLocaleString()
}

export function RulePackListPage() {
  const [tick, setTick] = useState(0)
  const packs = useMemo(() => listRulePacks(), [tick])
  const [creating, setCreating] = useState(false)
  const [name, setName] = useState("")
  const [description, setDescription] = useState("")
  const [version, setVersion] = useState("0.1.0")
  const [error, setError] = useState("")

  const refresh = () => setTick((n) => n + 1)

  const resetForm = () => {
    setName("")
    setDescription("")
    setVersion("0.1.0")
    setError("")
    setCreating(false)
  }

  const create = () => {
    if (!name.trim()) {
      setError("请填写规则名称")
      return
    }
    if (!version.trim()) {
      setError("请填写版本号")
      return
    }
    createRulePack({ name, description, version })
    resetForm()
    refresh()
  }

  const remove = (pack: RulePack) => {
    if (!window.confirm(`删除治理规则「${pack.name}」？规则库条目会一并删除。`)) return
    deleteRulePack(pack.id)
    refresh()
  }

  return (
    <WorkspaceLayout
      title="治理规则"
      description="规则列表与规则库。选数据后选用规则包即可治理。"
    >
      <section className="rounded-md border p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <h2 className="font-medium">治理规则列表</h2>
            <span className="text-xs text-muted-foreground">{packs.length} 条</span>
          </div>
          {!creating && (
            <Button onClick={() => setCreating(true)}>新建规则</Button>
          )}
        </div>

        {creating && (
          <div className="space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Input
                autoFocus
                className="min-w-[180px] flex-1"
                placeholder="规则名称"
                value={name}
                maxLength={80}
                aria-invalid={!!error}
                onChange={(e) => {
                  setName(e.target.value)
                  if (error) setError("")
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter") create()
                  if (e.key === "Escape") resetForm()
                }}
              />
              <Input
                className="min-w-[160px] flex-1"
                placeholder="说明（可选）"
                value={description}
                maxLength={200}
                onChange={(e) => setDescription(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") create()
                  if (e.key === "Escape") resetForm()
                }}
              />
              <Input
                className="w-[120px]"
                aria-label="版本号"
                placeholder="版本号"
                value={version}
                maxLength={32}
                onChange={(e) => setVersion(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") create()
                  if (e.key === "Escape") resetForm()
                }}
              />
              <Button onClick={create}>创建</Button>
              <Button variant="outline" onClick={resetForm}>
                取消
              </Button>
            </div>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
          </div>
        )}

        <Table>
          <TableHeader>
            <TableRow className="hover:bg-transparent">
              <TableHead>名称</TableHead>
              <TableHead className="w-[88px]">版本</TableHead>
              <TableHead className="w-[100px]">规则库条目</TableHead>
              <TableHead className="w-[180px]">更新时间</TableHead>
              <TableHead className="w-[200px] text-right">操作</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {packs.length === 0 ? (
              <TableRow className="hover:bg-transparent">
                <TableCell
                  colSpan={5}
                  className="h-24 text-center text-muted-foreground whitespace-normal"
                >
                  暂无规则，点击右上角新建。
                </TableCell>
              </TableRow>
            ) : (
              packs.map((pack) => (
                <TableRow key={pack.id}>
                  <TableCell className="max-w-[360px] whitespace-normal">
                    <div className="font-medium">{pack.name}</div>
                    {pack.description && (
                      <div className="mt-0.5 text-xs text-muted-foreground line-clamp-2">
                        {pack.description}
                      </div>
                    )}
                  </TableCell>
                  <TableCell className="tabular-nums text-muted-foreground">
                    {pack.version}
                  </TableCell>
                  <TableCell className="tabular-nums text-xs whitespace-normal">
                    {pack.items.length}
                    <div className="text-muted-foreground">
                      字段{" "}
                      {
                        pack.items.filter((i) => i.target.kind === "field_name")
                          .length
                      }{" "}
                      · 其它{" "}
                      {
                        pack.items.filter((i) => i.target.kind !== "field_name")
                          .length
                      }
                    </div>
                  </TableCell>
                  <TableCell className="text-xs text-muted-foreground">
                    {formatTime(pack.updated_at)}
                  </TableCell>
                  <TableCell className="text-right">
                    <div className="inline-flex flex-wrap justify-end gap-2">
                      <Button asChild size="sm">
                        <Link to={`/rules/${encodeURIComponent(pack.id)}`}>
                          编辑
                        </Link>
                      </Button>
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => remove(pack)}
                      >
                        删除
                      </Button>
                    </div>
                  </TableCell>
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </section>
    </WorkspaceLayout>
  )
}

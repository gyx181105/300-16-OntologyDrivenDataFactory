import { useState, type FormEvent } from "react"
import { useNavigate } from "react-router-dom"
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogDescription, DialogTrigger } from "@/components/ui/dialog"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { useCreateProject } from "@/hooks/use-projects"
import { ErrorState } from "@/components/common/ErrorState"
import { useWorkspaceStore } from "@/stores/workspace-store"
export function CreateProjectDialog() {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [code, setCode] = useState("")
  const [name, setName] = useState("")
  const mutation = useCreateProject()
  const selectProject = useWorkspaceStore(s => s.selectProject)
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (mutation.isPending || !code.trim() || !name.trim()) return
    try {
      const project = await mutation.mutateAsync({ code: code.trim(), name: name.trim() })
      selectProject(project.id)
      setCode(""); setName(""); setOpen(false)
      void navigate("/projects/" + encodeURIComponent(project.id))
    } catch { /* mutation state renders the error */ }
  }
  return <Dialog open={open} onOpenChange={value => { if (!mutation.isPending) { setOpen(value); if (value) mutation.reset() } }}>
    <DialogTrigger asChild><Button>创建项目</Button></DialogTrigger>
    <DialogContent><DialogHeader><DialogTitle>创建项目</DialogTitle><DialogDescription>新建治理项目，随后在项目下管理数据集。</DialogDescription></DialogHeader>
      <form onSubmit={submit} className="space-y-4">
        <div className="space-y-2"><Label htmlFor="project-code">项目编码</Label><Input id="project-code" required maxLength={64} value={code} onChange={e => setCode(e.target.value)} disabled={mutation.isPending} /></div>
        <div className="space-y-2"><Label htmlFor="project-name">项目名称</Label><Input id="project-name" required maxLength={200} value={name} onChange={e => setName(e.target.value)} disabled={mutation.isPending} /></div>
        {mutation.isError && <ErrorState error={mutation.error} />}
        <Button type="submit" disabled={mutation.isPending || !code.trim() || !name.trim()}>{mutation.isPending ? "创建中…" : "确认创建"}</Button>
      </form>
    </DialogContent>
  </Dialog>
}

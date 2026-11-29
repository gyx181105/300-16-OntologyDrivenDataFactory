import { Inbox } from "lucide-react"
import type { ReactNode } from "react"
export function EmptyState({ title, description, action }: { title: string; description?: string; action?: ReactNode }) {
  return <div className="flex min-h-48 flex-col items-center justify-center gap-3 rounded-md border border-dashed p-6 text-center">
    <Inbox size={24} className="text-muted-foreground" aria-hidden="true" />
    <h2 className="font-medium">{title}</h2>
    {description && <p className="text-sm text-muted-foreground">{description}</p>}
    {action}
  </div>
}

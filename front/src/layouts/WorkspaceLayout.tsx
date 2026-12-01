import type { ReactNode } from "react"

interface WorkspaceLayoutProps {
  title: string
  description?: string
  actions?: ReactNode
  toolbar?: ReactNode
  inspector?: ReactNode
  /** 六步生产页等已有阶段条时，隐藏重复大标题 */
  hideHeading?: boolean
  children: ReactNode
}

export function WorkspaceLayout({
  title,
  description,
  actions,
  toolbar,
  inspector,
  hideHeading = false,
  children,
}: WorkspaceLayoutProps) {
  return (
    <section className="odge-workspace flex min-h-full min-w-0 flex-col">
      {!hideHeading && (
        <div className="odge-page-heading flex flex-wrap items-start justify-between gap-3 border-b px-5 py-5">
          <div className="min-w-0">
            <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
            {description && (
              <p className="mt-1 text-sm text-muted-foreground">{description}</p>
            )}
          </div>
          {actions && (
            <div className="flex flex-wrap items-center gap-2">{actions}</div>
          )}
        </div>
      )}
      {hideHeading && (
        <h1 className="sr-only">
          {title}
          {description ? ` · ${description}` : ""}
        </h1>
      )}
      {toolbar && (
        <div className="flex flex-wrap items-center gap-2 border-b px-5 py-2">
          {toolbar}
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col lg:flex-row">
        <div className="odge-page-content min-w-0 flex-1 p-4 md:p-6">{children}</div>
        {inspector && (
          <aside
            aria-label="属性检查器"
            className="min-w-0 shrink-0 border-t bg-card p-4 lg:w-[var(--inspector-width)] lg:border-l lg:border-t-0"
          >
            {inspector}
          </aside>
        )}
      </div>
    </section>
  )
}

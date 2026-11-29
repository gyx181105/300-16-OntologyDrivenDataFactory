import { Database, PanelLeftClose, PanelLeftOpen } from "lucide-react"
import { NavLink } from "react-router-dom"
import { appRoutes, navigationGroups } from "@/app/router"
import { cn } from "@/lib/utils"

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  return (
    <aside id="workspace-navigation" className="flex min-h-0 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground" style={{ width: collapsed ? "var(--sidebar-collapsed-width)" : "var(--sidebar-width)" }}>
      <div className="flex h-[var(--header-height)] shrink-0 items-center gap-2 border-b px-3">
        {!collapsed && <><Database size={20} aria-hidden="true" /><span className="flex-1 font-semibold tracking-tight">ODGE <span className="text-xs font-normal text-muted-foreground">Data Factory</span></span></>}
        <button type="button" onClick={onToggle} aria-label={collapsed ? "展开导航" : "折叠导航"} aria-expanded={!collapsed} aria-controls="workspace-navigation" className="grid size-8 shrink-0 place-items-center rounded-md hover:bg-sidebar-accent">
          {collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
        </button>
      </div>
      <nav aria-label="主导航" className="workspace-scroll flex-1 px-2 py-3">
        {navigationGroups.map(group => (
          <section key={group.id} className="mb-4">
            {!collapsed && <h2 className="section-label mb-1 px-2">{group.title}</h2>}
            {appRoutes.filter(route => route.group === group.id).map(route => (
              <NavLink key={route.id} to={route.path} end={route.path === "/"} title={route.title} aria-label={route.title}
                className={({ isActive }) => cn("relative flex h-9 items-center gap-2 rounded-md px-2 text-sm hover:bg-sidebar-accent", collapsed && "justify-center", isActive && "bg-sidebar-accent font-medium text-sidebar-accent-foreground before:absolute before:left-0 before:h-4 before:w-0.5 before:bg-brand")}>
                <route.icon size={17} strokeWidth={1.6} aria-hidden="true" />
                {!collapsed && <span className="truncate">{route.title}</span>}
              </NavLink>
            ))}
          </section>
        ))}
      </nav>
    </aside>
  )
}

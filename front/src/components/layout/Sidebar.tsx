import { Database, PanelLeftClose, PanelLeftOpen } from "lucide-react"
import { useState } from "react"
import { NavLink, useLocation } from "react-router-dom"
import { appRoutes, navigationGroups } from "@/app/router"
import { cn } from "@/lib/utils"

export function Sidebar({ collapsed, onToggle }: { collapsed: boolean; onToggle: () => void }) {
  const businessIds=["dashboard","datasets","profiling","cognitive-v2","gir-v2","timeline","course-process","training-datasets","training-builds","exports"]
  const {pathname}=useLocation()
  const [advanced,setAdvanced]=useState(false)
  const groups=[{id:"business",title:"业务工作空间",routes:businessIds.flatMap(id=>appRoutes.filter(r=>r.id===id&&!r.hidden))},...navigationGroups.map(g=>({...g,routes:appRoutes.filter(r=>r.group===g.id&&!businessIds.includes(r.id)&&!r.hidden)})).filter(g=>g.routes.length)]
  const showAdvanced=advanced||groups.slice(1).some(g=>g.routes.some(r=>r.path===pathname))
  return (
    <aside id="workspace-navigation" className="flex min-h-0 shrink-0 flex-col border-r bg-sidebar text-sidebar-foreground" style={{ width: collapsed ? "var(--sidebar-collapsed-width)" : "var(--sidebar-width)" }}>
      <div className="flex h-[var(--header-height)] shrink-0 items-center gap-2 border-b px-3">
        {!collapsed && <><Database size={20} aria-hidden="true" /><span className="flex-1 font-semibold tracking-tight">ODGE <span className="text-xs font-normal text-muted-foreground">Data Factory</span></span></>}
        <button type="button" onClick={onToggle} aria-label={collapsed ? "展开导航" : "折叠导航"} aria-expanded={!collapsed} aria-controls="workspace-navigation" className="grid size-8 shrink-0 place-items-center rounded-md hover:bg-sidebar-accent">
          {collapsed ? <PanelLeftOpen size={17} /> : <PanelLeftClose size={17} />}
        </button>
      </div>
      <nav aria-label="主导航" className="workspace-scroll flex-1 px-2 py-3">
        {groups.filter(g=>g.id==="business"||g.id==="system"||showAdvanced).map(group => (
          <section key={group.id} className="mb-4">
            {!collapsed && <h2 className="section-label mb-1 px-2">{group.title}</h2>}
            {group.routes.map(route => (
              <NavLink key={route.id} to={route.path} end={route.path === "/"} title={route.title} aria-label={route.title}
                className={({ isActive }) => cn("relative flex h-9 items-center gap-2 rounded-md px-2 text-sm hover:bg-sidebar-accent", collapsed && "justify-center", isActive && "bg-sidebar-accent font-medium text-sidebar-accent-foreground before:absolute before:left-0 before:h-4 before:w-0.5 before:bg-brand")}>
                <route.icon size={17} strokeWidth={1.6} aria-hidden="true" />
                {!collapsed && <span className="truncate">{route.title}</span>}
              </NavLink>
            ))}
          </section>
        ))}
        <button type="button" aria-expanded={showAdvanced} title="高级技术功能" onClick={()=>setAdvanced(v=>!v)} className="w-full rounded-md border px-2 py-2 text-xs hover:bg-sidebar-accent">{collapsed?"技术":showAdvanced?"收起高级技术功能":"展开高级技术功能"}</button>
      </nav>
    </aside>
  )
}

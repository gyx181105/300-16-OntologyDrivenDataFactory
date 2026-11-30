import { ProductionBar } from "@/components/layout/ProductionBar"
import { useState } from "react"
import { Outlet } from "react-router-dom"
import { Sidebar } from "@/components/layout/Sidebar"
import { Header } from "@/components/layout/Header"
import { StatusBar } from "@/components/layout/StatusBar"

export function AppLayout() {
  const [collapsed, setCollapsed] = useState(() => window.innerWidth < 768)
  return (
    <div className="flex h-dvh min-w-0 flex-col overflow-hidden bg-background text-foreground">
      <a href="#workspace-main" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-background focus:p-2">跳转到工作空间</a>
      <div className="flex min-h-0 flex-1">
        <Sidebar collapsed={collapsed} onToggle={() => setCollapsed(value => !value)} />
        <div className="flex min-h-0 min-w-0 flex-1 flex-col">
          <Header />
          <ProductionBar />
          <main id="workspace-main" tabIndex={-1} className="workspace-scroll flex-1">
            <Outlet />
          </main>
        </div>
      </div>
      <StatusBar />
    </div>
  )
}

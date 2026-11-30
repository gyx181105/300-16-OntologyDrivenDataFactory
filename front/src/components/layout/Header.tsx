import { Monitor, Moon, Sun } from "lucide-react"
import { Link, useLocation } from "react-router-dom"
import { getRouteByPath, navigationGroups } from "@/app/router"
import { useTheme, type Theme } from "@/app/theme-provider"
import { useAuth, useAuthActions } from "@/features/auth/AuthGate"
import { Button } from "@/components/ui/button"

export function Header() {
  const { pathname } = useLocation()
  const route = getRouteByPath(pathname)
  const group = navigationGroups.find((item) => item.id === route?.group)
  const { theme, setTheme } = useTheme()
  const ThemeIcon = theme === "system" ? Monitor : theme === "dark" ? Moon : Sun
  const user = useAuth()
  const auth = useAuthActions()

  return (
    <header className="flex h-[var(--header-height)] shrink-0 items-center justify-between gap-3 border-b bg-background px-4">
      <nav aria-label="面包屑" className="flex min-w-0 items-center gap-2 text-sm">
        <Link to="/" className="shrink-0 text-muted-foreground hover:text-foreground">
          ODGE
        </Link>
        <span aria-hidden="true" className="text-muted-foreground">
          /
        </span>
        {group && (
          <>
            <span className="hidden text-muted-foreground sm:inline">{group.title}</span>
            <span aria-hidden="true" className="hidden text-muted-foreground sm:inline">
              /
            </span>
          </>
        )}
        <span aria-current="page" className="truncate font-medium">
          {route?.title ?? "页面不存在"}
        </span>
      </nav>
      <div className="flex shrink-0 items-center gap-2">
        <label className="flex items-center gap-2 text-muted-foreground">
          <ThemeIcon size={16} aria-hidden="true" />
          <select
            aria-label="界面主题"
            value={theme}
            onChange={(event) => setTheme(event.target.value as Theme)}
            className="rounded-md border bg-background px-2 py-1 text-xs text-foreground"
          >
            <option value="light">浅色</option>
            <option value="dark">深色</option>
            <option value="system">系统</option>
          </select>
        </label>
        {user && auth && (
          <>
            <span className="hidden text-xs text-muted-foreground md:inline">
              {user.username}
            </span>
            {user.role === "admin" && (
              <Button size="sm" variant="outline" onClick={() => auth.setManage(true)}>
                用户管理
              </Button>
            )}
            <Button size="sm" variant="ghost" disabled={auth.busy} onClick={() => void auth.logout()}>
              退出
            </Button>
          </>
        )}
      </div>
    </header>
  )
}

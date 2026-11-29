import { useQuery } from "@tanstack/react-query"
import { cn } from "@/lib/utils"

async function checkBackend(signal: AbortSignal): Promise<boolean> {
  const response = await fetch("/health", { signal, cache: "no-store" })
  if (!response.ok) throw new Error("Health endpoint unavailable")
  const body: unknown = await response.json()
  if (typeof body !== "object" || body === null) throw new Error("Invalid health response")
  return true
}

export function StatusBar() {
  const health = useQuery({
    queryKey: ["system", "health"],
    queryFn: ({ signal }) => checkBackend(signal),
    refetchInterval: 30_000,
    retry: false,
    staleTime: 0,
  })
  const state = health.isPaused ? "网络暂停" : health.isError ? "健康接口不可用" : health.isPending ? "检测中" : "健康接口可达"
  return (
    <footer className="flex h-[var(--statusbar-height)] shrink-0 items-center justify-between gap-2 border-t bg-sidebar px-3 text-xs text-muted-foreground">
      <span role="status" className="flex items-center gap-2">
        <span aria-hidden="true" className={cn("size-1.5 rounded-full", health.isPaused || health.isPending ? "bg-warning" : health.isError ? "bg-danger" : "bg-success")} />
        {state}
      </span>
      <span>ODGE Workspace · v0.1.0</span>
    </footer>
  )
}

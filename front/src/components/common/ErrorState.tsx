import { ApiError } from "@/api/errors"
import { Button } from "@/components/ui/button"
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return <div role="alert" className="space-y-3 rounded-md border p-4">
    <p className="font-medium text-destructive">{error instanceof ApiError ? error.message : "操作失败，请重试"}</p>
    {error instanceof ApiError && error.requestId && <p className="break-all font-mono text-xs text-muted-foreground">Request ID: {error.requestId}</p>}
    {onRetry && <Button type="button" variant="outline" size="sm" onClick={onRetry}>重试</Button>}
  </div>
}

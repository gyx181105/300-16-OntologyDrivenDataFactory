export function LoadingState({ label = "正在加载" }: { label?: string }) {
  return <div role="status" className="flex min-h-32 items-center justify-center gap-2 text-sm text-muted-foreground">
    <span className="size-4 animate-spin rounded-full border-2 border-current border-r-transparent motion-reduce:animate-none" aria-hidden="true" />{label}
  </div>
}

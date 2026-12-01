import type { ReactNode } from "react"
import { Badge } from "@/components/ui/badge"
import { cn } from "@/lib/utils"

export type StatusTone =
  | "ok"
  | "warn"
  | "danger"
  | "info"
  | "running"
  | "neutral"

const TONE_CLASS: Record<
  StatusTone,
  { text: string; dot: string; badge: string }
> = {
  ok: {
    text: "text-status-success",
    dot: "bg-status-success",
    badge:
      "border-status-success/30 bg-status-success/10 text-status-success",
  },
  warn: {
    text: "text-status-warning",
    dot: "bg-status-warning",
    badge:
      "border-status-warning/35 bg-status-warning/12 text-status-warning",
  },
  danger: {
    text: "text-status-error",
    dot: "bg-status-error",
    badge: "border-status-error/30 bg-status-error/10 text-status-error",
  },
  info: {
    text: "text-status-info",
    dot: "bg-status-info",
    badge: "border-status-info/30 bg-status-info/10 text-status-info",
  },
  running: {
    text: "text-status-info",
    dot: "bg-status-info",
    badge: "border-status-info/30 bg-status-info/10 text-status-info",
  },
  neutral: {
    text: "text-muted-foreground",
    dot: "bg-muted-foreground/50",
    badge: "border-border bg-muted/60 text-muted-foreground",
  },
}

export function StatusBadge({
  tone = "neutral",
  children,
  className,
  title,
}: {
  tone?: StatusTone
  children: ReactNode
  className?: string
  title?: string
}) {
  return (
    <Badge
      variant="outline"
      className={cn(TONE_CLASS[tone].badge, className)}
      title={title}
    >
      {children}
    </Badge>
  )
}

export function StatusDot({
  tone = "neutral",
  pulse = false,
  className,
}: {
  tone?: StatusTone
  pulse?: boolean
  className?: string
}) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "inline-block size-1.5 shrink-0 rounded-full",
        TONE_CLASS[tone].dot,
        (pulse || tone === "running") && "animate-pulse",
        className,
      )}
    />
  )
}

export function StatusText({
  tone = "neutral",
  pulse = false,
  children,
  className,
}: {
  tone?: StatusTone
  pulse?: boolean
  children: ReactNode
  className?: string
}) {
  return (
    <span
      className={cn(
        "type-body inline-flex items-center gap-1.5",
        TONE_CLASS[tone].text,
        className,
      )}
      data-tone={tone}
    >
      <StatusDot tone={tone} pulse={pulse} />
      {children}
    </span>
  )
}

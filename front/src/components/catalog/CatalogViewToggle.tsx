import { LayoutGrid, List } from "lucide-react"
import { cn } from "@/lib/utils"

export type CatalogView = "list" | "card"

/** 列表/卡片切换，对齐设计库 CatalogBrowser 的视图开关。 */
export function CatalogViewToggle({
  value,
  onChange,
  className,
}: {
  value: CatalogView
  onChange: (view: CatalogView) => void
  className?: string
}) {
  return (
    <div
      role="group"
      aria-label="列表或卡片"
      className={cn(
        "inline-flex rounded-md border bg-background p-0.5",
        className,
      )}
    >
      <button
        type="button"
        aria-label="列表"
        aria-pressed={value === "list"}
        className={cn(
          "inline-flex size-8 items-center justify-center rounded-sm text-muted-foreground hover:text-foreground",
          value === "list" && "bg-muted text-foreground",
        )}
        onClick={() => onChange("list")}
      >
        <List size={16} />
      </button>
      <button
        type="button"
        aria-label="卡片"
        aria-pressed={value === "card"}
        className={cn(
          "inline-flex size-8 items-center justify-center rounded-sm text-muted-foreground hover:text-foreground",
          value === "card" && "bg-muted text-foreground",
        )}
        onClick={() => onChange("card")}
      >
        <LayoutGrid size={16} />
      </button>
    </div>
  )
}

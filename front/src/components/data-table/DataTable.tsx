import { useRef, useState } from "react"
import { flexRender, getCoreRowModel, getFilteredRowModel, getSortedRowModel, useReactTable, type ColumnDef, type SortingState } from "@tanstack/react-table"
import { useVirtualizer } from "@tanstack/react-virtual"
export function DataTable<T>({ data, columns, getRowId, onSelect }: { data: T[]; columns: ColumnDef<T>[]; getRowId: (row: T) => string; onSelect?: (row: T) => void }) {
  const [filter, setFilter] = useState("")
  const [sorting, setSorting] = useState<SortingState>([])
  const ref = useRef<HTMLDivElement>(null)
  const table = useReactTable({ data, columns, getRowId, state: { globalFilter: filter, sorting }, onGlobalFilterChange: setFilter, onSortingChange: setSorting, getCoreRowModel: getCoreRowModel(), getFilteredRowModel: getFilteredRowModel(), getSortedRowModel: getSortedRowModel() })
  const rows = table.getRowModel().rows
  const virtual = useVirtualizer({ count: rows.length, getScrollElement: () => ref.current, estimateSize: () => 36, overscan: 10, scrollMargin: 36 })
  const template = columns.map(() => "minmax(140px, 1fr)").join(" ")
  return <div className="space-y-2">
    <div className="flex items-center gap-3"><input aria-label="检索字段" placeholder="检索字段" className="rounded-md border bg-background px-3 py-2" value={filter} onChange={e => { setFilter(e.target.value); if(ref.current) ref.current.scrollTop = 0 }} /><span className="text-xs text-muted-foreground">{rows.length.toLocaleString()} / {data.length.toLocaleString()}</span></div>
    <div ref={ref} className="h-[480px] overflow-auto rounded-md border" role="table" aria-rowcount={rows.length + 1}>
      <div className="sticky top-0 z-10 grid h-9 border-b bg-muted" style={{ gridTemplateColumns: template }} role="row">{table.getFlatHeaders().map(h => <div key={h.id} role="columnheader" className="min-w-0 px-2"><button type="button" className="h-9 w-full truncate text-left text-xs" onClick={h.column.getToggleSortingHandler()} disabled={!h.column.getCanSort()}>{flexRender(h.column.columnDef.header, h.getContext())}{h.column.getIsSorted() === "asc" ? " ↑" : h.column.getIsSorted() === "desc" ? " ↓" : ""}</button></div>)}</div>
      <div style={{ height: virtual.getTotalSize(), position: "relative" }} role="rowgroup">{virtual.getVirtualItems().map(item => { const row = rows[item.index]; if (!row) return null; return <div key={row.id} role="row" aria-rowindex={item.index + 2} className="absolute grid w-full border-b hover:bg-muted" style={{ gridTemplateColumns: template, height: item.size, transform: "translateY(" + (item.start - 36) + "px)" }}>{row.getVisibleCells().map((cell, index) => <div key={cell.id} role="cell" className="min-w-0 truncate px-2 leading-9 text-sm">{index === 0 && onSelect ? <button type="button" className="w-full truncate text-left underline-offset-2 hover:underline" onClick={() => onSelect(row.original)}>{flexRender(cell.column.columnDef.cell, cell.getContext())}</button> : flexRender(cell.column.columnDef.cell, cell.getContext())}</div>)}</div> })}</div>
      {!rows.length && <p className="p-4 text-sm text-muted-foreground">没有匹配记录</p>}
    </div>
  </div>
}

import { useMemo, useState } from "react"
import { ReactFlow, Background, Controls, type Node, type Edge } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
import type { FieldContextGraph } from "@/types/semantic"
const PAGE_SIZE=80
export function ContextGraph({graph}:{graph:FieldContextGraph}) {
 const [page,setPage]=useState(0)
 const pages=Math.max(1,Math.ceil(graph.nodes.length/PAGE_SIZE))
 const current=Math.min(page,pages-1)
 const {nodes,edges}=useMemo(()=>{
  const visible=graph.nodes.slice(current*PAGE_SIZE,(current+1)*PAGE_SIZE)
  const ids=new Set(visible.map(n=>n.ordinal))
  const nodes:Node[]=visible.map((n,i)=>({id:String(n.ordinal),position:{x:(i%4)*220,y:Math.floor(i/4)*90},data:{label:n.name+" · "+n.physical_type},draggable:false,style:{width:190,fontSize:12,background:"var(--card)",color:"var(--foreground)",borderColor:"var(--border)"}}))
  const edges:Edge[]=graph.edges.filter(e=>ids.has(e.source)&&ids.has(e.target)).map((e,i)=>({id:String(i),source:String(e.source),target:String(e.target),label:e.relation==="same_normalized_name"?"同名":"",style:{stroke:e.relation==="same_normalized_name"?"var(--brand)":"var(--muted-foreground)",strokeDasharray:e.relation==="adjacent"?"4 4":undefined}}))
  return {nodes,edges}
 },[graph,current])
 return <div className="space-y-2"><div className="flex flex-wrap items-center gap-3 text-sm"><button className="rounded border px-2 py-1" disabled={current===0} onClick={()=>setPage(current-1)}>上一页</button><span>{current+1}/{pages} · 显示 {nodes.length} 节点、{edges.length} 边</span><button className="rounded border px-2 py-1" disabled={current+1>=pages} onClick={()=>setPage(current+1)}>下一页</button></div><p className="text-xs text-muted-foreground">虚线：字段相邻；红线：归一化同名。跨页边不显示；不代表外键或临床因果关系。</p><div className="h-[540px] rounded border"><ReactFlow key={current} nodes={nodes} edges={edges} fitView nodesConnectable={false} nodesDraggable={false}><Background/><Controls showInteractive={false}/></ReactFlow></div></div>
}

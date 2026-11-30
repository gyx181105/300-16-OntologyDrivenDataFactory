import { ReactFlow, Background, Controls, type Node, type Edge } from "@xyflow/react"
import "@xyflow/react/dist/style.css"
type Step={node_id:string;depends_on:string[];operator:{kind:string;field_id:string}}
export function GirV2Dag({steps,columns}:{steps:Step[];columns:Record<string,string>}){
 const depth=new Map<string,number>()
 const pending=new Map(steps.map(s=>[s.node_id,s]))
 while(pending.size){
   let progress=false
   for(const [id,s] of pending){
     if(s.depends_on.every(d=>depth.has(d))){
       depth.set(id,Math.max(-1,...s.depends_on.map(d=>depth.get(d)??0))+1)
       pending.delete(id);progress=true
     }
   }
   if(!progress)return <p className="text-sm">依赖关系无效</p>
 }
 if(steps.length>150)return <p className="text-sm text-muted-foreground">超过 150 个节点，请使用下方依赖表。</p>
 const lanes=new Map<number,number>()
 const nodes:Node[]=steps.map(s=>{
   const d=depth.get(s.node_id)??0
   const lane=lanes.get(d)??0;lanes.set(d,lane+1)
   return {id:s.node_id,position:{x:d*240,y:lane*90},data:{label:s.operator.kind+" · "+(columns[s.operator.field_id]??s.operator.field_id)},sourcePosition:"right" as Node["sourcePosition"],targetPosition:"left" as Node["targetPosition"],style:{width:210,fontSize:12,border:"1px solid var(--border)",background:"var(--background)",color:"var(--foreground)",borderRadius:6}}
 })
 const edges:Edge[]=steps.flatMap(s=>s.depends_on.map(d=>({id:d+"-"+s.node_id,source:d,target:s.node_id})))
 return <div className="h-[360px] rounded-md border"><ReactFlow nodes={nodes} edges={edges} fitView nodesDraggable={false} nodesConnectable={false} elementsSelectable><Background/><Controls showInteractive={false}/></ReactFlow></div>
}

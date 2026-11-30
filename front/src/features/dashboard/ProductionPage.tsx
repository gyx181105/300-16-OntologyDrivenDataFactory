import { Link } from "react-router-dom"
import { ArrowRight } from "lucide-react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { productionSteps } from "@/components/layout/ProductionBar"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { useProductionProgress } from "@/hooks/use-production-progress"
import { Button } from "@/components/ui/button"
function Progress({projectId,datasetId}:{projectId:string;datasetId:string}){
 const q=useProductionProgress(projectId,datasetId)
 const p=q.data
 if(q.isError)return <section className="border rounded-lg p-4"><p role="alert" className="text-destructive text-sm">{q.error.message}</p><Button variant="outline" onClick={()=>void q.refetch()}>重试</Button></section>
 if(!p)return <p className="text-sm text-muted-foreground">正在读取已保存的业务进度…</p>
 const count=Object.keys(p.reviewed).length
 const job=p.latest_job
 const next=p.next_offset!==null?{path:"/cognitive-v2",title:"继续审核未处理字段"}:job?.status==="validated"?p.latest_job_registered?{path:"/learning-factory",title:"查看训练样本与知识回流"}:{path:"/exports",title:"注册治理产物"}:{path:"/gir-v2",title:job?.status==="approved"?"继续执行治理":job?.status==="review_required"?"继续审批治理计划":job?.status==="running"?"查看执行状态":"配置治理策略"}
 return <section className="rounded-lg border p-5 space-y-4"><div className="flex items-center justify-between"><h2 className="font-semibold">继续上次工作</h2><Button variant="outline" onClick={()=>void q.refetch()} disabled={q.isFetching}>刷新进度</Button></div><div className="grid grid-cols-2 lg:grid-cols-4 gap-3">{[["字段总数",p.total_fields],["已审核",count],["已映射",p.mapped],["已注册资产（最近100项）",p.asset_count]].map(([k,v])=><div key={k} className="border rounded-md p-3"><p className="text-xs text-muted-foreground">{k}</p><p className="text-2xl font-semibold tabular-nums">{v}</p></div>)}</div><div className="h-2 rounded bg-muted overflow-hidden"><div className="h-full bg-emerald-700" style={{width:count/Math.max(1,p.total_fields)*100+"%"}}/></div><p className="text-xs text-muted-foreground">审核进度包含接受、纠正和拒绝。最近治理任务：{job?({review_required:"待审批",approved:"已审批",running:"执行中",validated:"已完成",failed:"失败"} as Record<string,string>)[job.status]??job.status:"尚未创建"}</p><Link className="inline-flex items-center gap-2 rounded-md bg-foreground text-background px-4 py-2 text-sm" to={next.path}>{next.title}<ArrowRight size={15}/></Link><p className="text-xs text-muted-foreground">建议按全字段审核流程继续，也可直接进入治理已确认的部分字段。任务状态不代表最新本体下的计划仍然有效。</p></section>
}
export function ProductionPage(){
 return <WorkspaceLayout title="数据生产工作台" description="选择顶部工作空间，按业务阶段完成数据生产与知识回流。">
 <div className="mx-auto max-w-5xl space-y-5"><section className="rounded-lg border p-5"><p className="text-xs tracking-widest text-muted-foreground">COGNITIVE DATA FACTORY</p><h2 className="mt-2 text-2xl font-semibold tracking-tight">从原始数据到可信资产</h2></section><DatasetSelector>{(projectId,datasetId)=><Progress projectId={projectId} datasetId={datasetId}/>}</DatasetSelector><div className="grid gap-3 md:grid-cols-2">{productionSteps.map((s,i)=><Link key={s.path} to={s.path} className="group rounded-lg border p-5 hover:bg-muted/40"><div className="flex items-center justify-between"><span className="font-mono text-xs text-muted-foreground">STEP {String(i+1).padStart(2,"0")}</span><ArrowRight size={17} className="text-muted-foreground"/></div><h3 className="mt-3 text-lg font-medium">{s.title}</h3><p className="mt-2 text-sm text-muted-foreground">{s.hint}</p><span className="mt-4 inline-block text-sm font-medium underline underline-offset-4">进入{s.title}</span></Link>)}</div></div>
 </WorkspaceLayout>
}

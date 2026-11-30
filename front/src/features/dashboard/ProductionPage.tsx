import { Link } from "react-router-dom"
import { ArrowRight } from "lucide-react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { productionSteps } from "@/components/layout/ProductionBar"
export function ProductionPage(){
 return <WorkspaceLayout title="数据生产工作台" description="选择顶部工作空间，按业务阶段完成数据生产与知识回流。">
 <div className="mx-auto max-w-5xl space-y-5"><section className="rounded-lg border p-5"><p className="text-xs tracking-widest text-muted-foreground">COGNITIVE DATA FACTORY</p><h2 className="mt-2 text-2xl font-semibold tracking-tight">从原始数据到可信资产</h2><p className="mt-2 text-sm text-muted-foreground">所有阶段共享顶部项目与数据集。以下为操作导航，不代表任务已经完成。</p></section><div className="grid gap-3 md:grid-cols-2">{productionSteps.map((s,i)=><Link key={s.path} to={s.path} className="group rounded-lg border p-5 hover:bg-muted/40"><div className="flex items-center justify-between"><span className="font-mono text-xs text-muted-foreground">STEP {String(i+1).padStart(2,"0")}</span><ArrowRight size={17} className="text-muted-foreground"/></div><h3 className="mt-3 text-lg font-medium">{s.title}</h3><p className="mt-2 text-sm text-muted-foreground">{s.hint}</p><span className="mt-4 inline-block text-sm font-medium underline underline-offset-4">进入{s.title}</span></Link>)}</div></div>
 </WorkspaceLayout>
}

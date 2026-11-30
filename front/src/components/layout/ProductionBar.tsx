import { Link, useLocation } from "react-router-dom"
import { ArrowRight, Database, FolderKanban } from "lucide-react"
import { useProjects } from "@/hooks/use-projects"
import { useDatasets } from "@/hooks/use-datasets"
import { useWorkspaceStore } from "@/stores/workspace-store"

export const productionSteps=[
 {path:"/datasets",title:"导入数据",hint:"上传 CSV 或选择已有数据集"},
 {path:"/profiling",title:"数据画像",hint:"检查字段类型、缺失值与分布"},
 {path:"/cognitive-v2",title:"识别与审核",hint:"分析当前批次，逐个确认、纠正或拒绝映射"},
 {path:"/gir-v2",title:"治理生产",hint:"添加策略 → 编译 → 保存 → 审批 → 执行"},
 {path:"/exports",title:"数据资产",hint:"注册已完成任务，查看质量与血缘"},
 {path:"/learning-factory",title:"持续学习",hint:"重新构建样本，检查知识回流并导出"},
]
export function ProductionBar(){
 const projects=useProjects()
 const store=useWorkspaceStore()
 const projectId=projects.data?.some(p=>p.id===store.projectId)?store.projectId:""
 const datasets=useDatasets(projectId)
 const datasetId=datasets.data?.some(d=>d.id===store.datasetId)?store.datasetId:""
 const {pathname}=useLocation()
 const step=productionSteps.findIndex(s=>s.path===pathname)
 return <div className="shrink-0 border-b bg-background">
 <div className="flex flex-wrap items-center gap-3 px-5 py-2 text-sm">
 <span className="text-xs font-medium text-muted-foreground">当前工作空间</span>
 <label className="flex min-w-0 items-center gap-2"><FolderKanban size={15}/><select aria-label="全局项目" className="max-w-52 rounded-md border bg-background px-2 py-1.5" value={projectId} onChange={e=>store.selectProject(e.target.value)}><option value="">选择项目</option>{projects.data?.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
 <label className="flex min-w-0 items-center gap-2"><Database size={15}/><select aria-label="全局数据集" className="max-w-60 rounded-md border bg-background px-2 py-1.5" disabled={!projectId} value={datasetId} onChange={e=>store.selectDataset(projectId,e.target.value)}><option value="">选择数据集</option>{datasets.data?.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label>
 <Link to="/production" className="ml-auto text-xs font-medium underline underline-offset-4">数据生产工作台</Link>
 {(projects.isError||datasets.isError)&&<button className="text-xs text-destructive underline" onClick={()=>{void projects.refetch();if(projectId)void datasets.refetch()}}>加载失败，重试</button>}
 </div>
 {step>=0&&<div className="border-t px-5 py-2 space-y-2"><nav aria-label="数据生产阶段" className="flex flex-wrap items-center gap-2">{productionSteps.map((s,i)=><Link key={s.path} to={s.path} aria-current={step===i?"step":undefined} className={"rounded-md px-2 py-1 text-xs "+(step===i?"bg-foreground text-background font-medium":"text-muted-foreground hover:bg-muted")}>{String(i+1).padStart(2,"0")} {s.title}</Link>)}</nav><div className="flex flex-wrap items-center gap-3 text-xs"><span className="text-muted-foreground">{productionSteps[step]?.hint}</span>{productionSteps[step+1]&&<Link className="ml-auto inline-flex items-center gap-1 font-medium underline underline-offset-4" to={productionSteps[step+1]!.path}>前往下一阶段 <ArrowRight size={13}/></Link>}</div></div>}
 </div>
}

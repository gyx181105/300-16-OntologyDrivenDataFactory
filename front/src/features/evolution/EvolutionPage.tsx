import { useState } from "react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { Button } from "@/components/ui/button"
import { apiClient } from "@/api/client"
type Proposal={alias:string;concept_id:string;physical_type:string;support:number;feedback_ids:string[]}
type Result={ontology_id:string;ontology_version:string;proposals:Proposal[]}
function Evolution({projectId,datasetId}:{projectId:string;datasetId:string}){
 const [data,setData]=useState<Result|null>(null)
 const [busy,setBusy]=useState(false)
 const [error,setError]=useState("")
 async function load(){setBusy(true);setError("");try{setData((await apiClient.get<Result>("/projects/"+encodeURIComponent(projectId)+"/datasets/"+encodeURIComponent(datasetId)+"/evolution")).data)}catch{setError("演进建议读取失败")}finally{setBusy(false)}}
 function download(){if(!data)return;const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:"application/json"}));const a=document.createElement("a");a.href=url;a.download="ontology-proposals.json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
 return <div className="space-y-4"><div className="flex gap-2"><Button disabled={busy} onClick={()=>void load()}>生成演进建议</Button><Button variant="outline" disabled={!data} onClick={download}>导出建议</Button></div><p className="text-sm text-muted-foreground">项目级审核经验生成别名建议；不会修改正式本体。</p>{error&&<p role="alert">{error}</p>}{data&&<><p className="text-sm">{data.ontology_id} / {data.ontology_version} · {data.proposals.length} 条建议</p><div className="overflow-auto rounded border"><table className="w-full text-left text-sm"><thead><tr>{["建议别名","目标概念","物理类型","支持记录","状态"].map(t=><th key={t} className="p-3">{t}</th>)}</tr></thead><tbody>{data.proposals.map(p=><tr key={p.alias+":"+p.physical_type} className="border-t"><td className="p-3">{p.alias}</td><td className="p-3">{p.concept_id}</td><td className="p-3">{p.physical_type}</td><td className="p-3">{p.support}</td><td className="p-3">待审核</td></tr>)}</tbody></table></div>{!data.proposals.length&&<p>暂无无冲突的新别名建议。</p>}</>}</div>
}
export function EvolutionPage(){return <WorkspaceLayout title="知识演进" description="审核经验与本体演进建议"><DatasetSelector>{(projectId,datasetId)=><Evolution key={projectId+":"+datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

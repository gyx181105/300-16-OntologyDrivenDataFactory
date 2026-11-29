import { useState } from "react"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { useAlignment } from "@/hooks/use-ontology"
import { useGovernancePreview } from "@/hooks/use-governance-preview"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import type { Policies } from "@/types/gir"
import { RuleEditor } from "./RuleEditor"
import { WorkflowCanvas } from "./WorkflowCanvas"
import { JobConsole } from "./JobConsole"
import { ExecutionPreview } from "./ExecutionPreview"
function Planner({projectId,datasetId}:{projectId:string;datasetId:string}){
 const alignment=useAlignment(projectId,datasetId)
 const preview=useGovernancePreview(projectId,datasetId)
 const [policies,setPolicies]=useState<Policies>({})
 return <div className="space-y-4"><Button disabled={alignment.isFetching||preview.isPending} onClick={()=>{setPolicies({});preview.reset();void alignment.refetch()}}>{alignment.isFetching?"计算中…":"加载字段映射"}</Button>{alignment.isError&&<ErrorState error={alignment.error} onRetry={()=>void alignment.refetch()}/>}{alignment.data&& !alignment.isFetching && <><RuleEditor fields={alignment.data.fields} policies={policies} disabled={preview.isPending} onChange={p=>{setPolicies(p);preview.reset()}}/><Button disabled={!Object.keys(policies).length||preview.isPending} onClick={()=>preview.mutate(policies)}>{preview.isPending?"生成中…":"生成治理计划"}</Button></>}{preview.isError&&<ErrorState error={preview.error} onRetry={()=>preview.mutate(policies)}/>}{preview.data&&<><WorkflowCanvas plan={preview.data.plan}/><ExecutionPreview preview={preview.data}/></>}<JobConsole projectId={projectId} datasetId={datasetId} policies={policies}/></div>
}
export function GovernancePlanPage(){return <WorkspaceLayout title="治理计划" description="GIR 显式规则与执行前预览"><DatasetSelector>{(projectId,datasetId)=><Planner key={datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

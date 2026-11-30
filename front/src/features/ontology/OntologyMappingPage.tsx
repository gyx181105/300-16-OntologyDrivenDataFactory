import { MappingReview } from "./MappingReview"
import { useState } from "react"
import type { ColumnDef } from "@tanstack/react-table"
import { WorkspaceLayout } from "@/layouts/WorkspaceLayout"
import { DatasetSelector } from "@/features/metadata/DatasetSelector"
import { DataTable } from "@/components/data-table/DataTable"
import { Button } from "@/components/ui/button"
import { ErrorState } from "@/components/common/ErrorState"
import { LoadingState } from "@/components/common/LoadingState"
import { useOntology,useAlignment } from "@/hooks/use-ontology"
import { ConceptBrowser } from "./ConceptBrowser"
import { SIRInspector } from "./SIRInspector"
import type { SIRField } from "@/types/ontology"
const columns:ColumnDef<SIRField>[]=[{accessorKey:"physical_name",header:"字段名称"},{accessorKey:"semantic_type",header:"USTS"},{accessorKey:"proposed_concept_id",header:"建议概念"},{accessorKey:"status",header:"映射状态"}]
function Mapping({projectId,datasetId}:{projectId:string;datasetId:string}){
 const ontology=useOntology(projectId,datasetId)
 const alignment=useAlignment(projectId,datasetId)
 const [selected,setSelected]=useState<string>("")
 const [tab,setTab]=useState<"mapping"|"concepts">("mapping")
 if(ontology.isPending)return <LoadingState label="读取本体快照"/>
 if(ontology.isError)return <ErrorState error={ontology.error} onRetry={()=>void ontology.refetch()}/>
 const result=alignment.data
 return <div className="space-y-3"><p className="text-sm text-muted-foreground">本地本体：{ontology.data.ontology_id} / {ontology.data.version} · 只读建议</p><div className="flex gap-2"><Button variant={tab==="mapping"?"default":"outline"} onClick={()=>setTab("mapping")}>字段映射</Button><Button variant={tab==="concepts"?"default":"outline"} onClick={()=>setTab("concepts")}>概念目录</Button></div>{tab==="concepts"?<ConceptBrowser snapshot={ontology.data}/>:<><Button disabled={alignment.isFetching} onClick={()=>void alignment.refetch()}>{alignment.isFetching?"计算中…":"计算本体映射"}</Button>{alignment.isError&&<ErrorState error={alignment.error} onRetry={()=>void alignment.refetch()}/>}{result&&<><p className="text-xs text-muted-foreground">结果版本：{result.ontology_id}/{result.ontology_version} · 样本 {result.sampled_rows} 行 · {result.truncated?"前缀采样":"全量行"}</p><div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]"><DataTable data={result.fields} columns={columns} getRowId={r=>r.field_id} onSelect={r=>setSelected(r.field_id)}/><aside className="rounded border p-4"><SIRInspector field={result.fields.find(r=>r.field_id===selected)??null}/>{result.fields.filter(r=>r.field_id===selected).map(field=><MappingReview key={field.field_id} projectId={projectId} datasetId={datasetId} field={field} snapshot={ontology.data}/>)}</aside></div></>}</>}</div>
}
export function OntologyMappingPage(){return <WorkspaceLayout title="本体映射" description="领域概念对齐与 SIR 证据"><DatasetSelector>{(projectId,datasetId)=><Mapping key={datasetId} projectId={projectId} datasetId={datasetId}/>}</DatasetSelector></WorkspaceLayout>}

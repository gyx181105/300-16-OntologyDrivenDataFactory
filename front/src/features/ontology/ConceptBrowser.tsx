import type { ColumnDef } from "@tanstack/react-table"
import { DataTable } from "@/components/data-table/DataTable"
import type { Concept,OntologySnapshot } from "@/types/ontology"
const columns:ColumnDef<Concept>[]=[{accessorKey:"label",header:"概念名称"},{accessorKey:"concept_id",header:"概念 ID"},{accessorKey:"semantic_type",header:"语义类型"},{id:"aliases",accessorFn:r=>r.aliases.join(" / "),header:"别名"}]
export function ConceptBrowser({snapshot}:{snapshot:OntologySnapshot}){
 return <div className="space-y-2"><p className="text-sm text-muted-foreground">{snapshot.ontology_id} · v{snapshot.version} · {snapshot.concepts.length} 个概念</p><DataTable data={snapshot.concepts} columns={columns} getRowId={r=>r.concept_id}/></div>
}

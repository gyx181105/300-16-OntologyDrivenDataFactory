import { ConfidenceScore } from "@/components/common/ConfidenceScore"
import type { SIRField } from "@/types/ontology"
import { ConstraintResult } from "./ConstraintResult"
export function MappingCandidatePanel({field}:{field:SIRField}){
 return <div className="space-y-2"><h3 className="font-medium">候选概念</h3>{field.concept_candidates.map(c=><div key={c.concept_id} className="space-y-2 rounded border p-3 text-sm"><p className="break-all font-medium">{c.concept_id}</p><ConfidenceScore score={c.score}/>{Object.entries(c.evidence).map(([k,v])=><p key={k} className="text-xs">{k}: {v.toFixed(3)}</p>)}<ConstraintResult violations={c.violations}/></div>)}{!field.concept_candidates.length&&<p className="text-sm text-muted-foreground">无候选概念</p>}</div>
}

import { apiClient } from "@/api/client"
import { datasetPath } from "@/api/metadata"
import type { OntologySnapshot, AlignmentResponse } from "@/types/ontology"
export async function getOntology(projectId:string,datasetId:string,signal?:AbortSignal){
 return (await apiClient.get<OntologySnapshot>(datasetPath(projectId,datasetId)+"/ontology",{signal})).data
}
export async function getAlignment(projectId:string,datasetId:string,signal?:AbortSignal){
 return (await apiClient.get<AlignmentResponse>(datasetPath(projectId,datasetId)+"/alignment",{signal,timeout:120000})).data
}

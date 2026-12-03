import { apiClient } from "@/api/client"
import { datasetPath } from "@/api/metadata"
import type { OntologySnapshot } from "@/types/ontology"

export async function getOntology(projectId: string, datasetId: string, signal?: AbortSignal) {
  return (
    await apiClient.get<OntologySnapshot>(datasetPath(projectId, datasetId) + "/ontology", {
      signal,
    })
  ).data
}

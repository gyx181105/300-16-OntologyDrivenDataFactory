import { create } from "zustand"
import { persist } from "zustand/middleware"
interface WorkspaceState {
  projectId: string
  datasetId: string
  selectProject: (id: string) => void
  selectDataset: (projectId: string, datasetId: string) => void
}
export const useWorkspaceStore = create<WorkspaceState>()(persist(set => ({
  projectId: "", datasetId: "",
  selectProject: projectId => set(s => s.projectId === projectId ? s : {projectId,datasetId:""}),
  selectDataset: (projectId,datasetId) => set({projectId,datasetId}),
}),{name:"odge-workspace-v2",partialize:s=>({projectId:s.projectId,datasetId:s.datasetId})}))

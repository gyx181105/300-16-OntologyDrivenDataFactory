import { create } from "zustand"
interface WorkspaceState {
  projectId: string
  selectProject: (id: string) => void
}
export const useWorkspaceStore = create<WorkspaceState>(set => ({
  projectId: "",
  selectProject: projectId => set({ projectId }),
}))

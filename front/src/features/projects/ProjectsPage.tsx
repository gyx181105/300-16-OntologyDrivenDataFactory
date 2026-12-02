import { Navigate } from "react-router-dom"

/** 项目列表已并入工作台；保留路径兼容。 */
export function ProjectsPage() {
  return <Navigate to="/" replace />
}

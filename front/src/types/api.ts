export interface ApiErrorBody { code: string; message: string; action?: string; retryable?: boolean }
export type ApiEnvelope<T> = { success: true; data: T; error: null; request_id: string } | { success: false; data: null; error: ApiErrorBody; request_id: string }
export interface Project { id: string; code: string; name: string; status: string }
export interface ProjectInput { code: string; name: string }
export interface Dataset {
  id: string
  name: string
  row_count: number
  field_count: number
  created_at: string
}
export interface GovernanceJob { id: string; dataset_id: string; status: string; report: unknown }
export interface SystemInfo {
  application: { name: string; full_name: string; version: string; environment: string; uptime_seconds: number }
  status: { ready: boolean; state: string }
  capabilities: Record<string, { initialized: boolean; type?: string; provider?: string; configured_enabled?: boolean }>
}
export interface SystemVersion { application: string; application_version: string; api_version: string; api_prefix: string }

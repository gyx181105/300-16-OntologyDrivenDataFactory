import { useQuery } from "@tanstack/react-query"
import {
  getLlmUsage,
  getSystemInfo,
  getSystemModels,
  getSystemVersion,
} from "@/api/system"
import { queryKeys } from "@/api/query-keys"
export function useSystemInfo() {
  return useQuery({ queryKey: queryKeys.system.info, queryFn: ({ signal }) => getSystemInfo(signal), refetchInterval: 30_000 })
}
export function useSystemVersion() {
  return useQuery({ queryKey: queryKeys.system.version, queryFn: ({ signal }) => getSystemVersion(signal) })
}
export function useSystemModels() {
  return useQuery({ queryKey: queryKeys.system.models, queryFn: ({ signal }) => getSystemModels(signal) })
}
export function useLlmUsage(limit = 100) {
  return useQuery({
    queryKey: queryKeys.system.llmUsage(limit),
    queryFn: ({ signal }) => getLlmUsage(limit, signal),
    refetchInterval: 30_000,
  })
}

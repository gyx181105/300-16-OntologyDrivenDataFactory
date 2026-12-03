export const queryKeys = {
  system: {
    health: ["system", "health"] as const,
    info: ["system", "info"] as const,
    version: ["system", "version"] as const,
    models: ["system", "models"] as const,
    llmUsage: (limit: number) => ["system", "llm-usage", limit] as const,
  },
  projects: { all: ["projects"] as const },
  datasets: { byProject: (projectId: string) => ["datasets", projectId] as const },
  jobs: { detail: (jobId: string) => ["jobs", jobId] as const },
}

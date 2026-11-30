export type ModelProvider =
  | "local"
  | "ollama"
  | "openai"
  | "vllm"
  | "llama_cpp"
  | "siliconflow"
  | "dashscope"
  | "deepseek"

export type ModelSlotName =
  | "embedding"
  | "reranker"
  | "semantic_llm"
  | "expert_llm"

export interface ModelSlotConfig {
  provider: ModelProvider | string
  model: string
  timeout_seconds?: number
  batch_size?: number
  max_tokens?: number
  dimension?: number
  base_url?: string
  api_key_env?: string
  api_key_configured?: boolean
  requires_api_key?: boolean
}

export interface ModelsPublicConfig {
  schema_version: string
  embedding: ModelSlotConfig
  reranker: ModelSlotConfig
  semantic_llm: ModelSlotConfig
  expert_llm: ModelSlotConfig
  local_inference: { enabled: boolean }
  security: {
    external_api_enabled: boolean
    synthetic_benchmark_allowed: boolean
  }
  source?: {
    defaults: string
    runtime: string
  }
}

export type ModelSlotUpdate = {
  provider: ModelProvider
  model: string
  dimension?: number
  base_url?: string | null
  timeout_seconds?: number
  batch_size?: number
  max_tokens?: number
  /** omit = keep; "" = clear; value = set */
  api_key?: string
}

export type ModelsUpdatePayload = {
  embedding?: ModelSlotUpdate
  reranker?: ModelSlotUpdate
  semantic_llm?: ModelSlotUpdate
  expert_llm?: ModelSlotUpdate
  local_inference?: { enabled: boolean }
  security?: {
    external_api_enabled: boolean
    synthetic_benchmark_allowed: boolean
  }
}

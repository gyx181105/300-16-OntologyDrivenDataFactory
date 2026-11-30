/**
 * ODGE 前端模型配置镜像。
 * 与 back/configs/models.yaml 保持一致；运行时以 /system/models 为准。
 */
export const modelsConfig = Object.freeze({
  schemaVersion: "2.0.0",
  embedding: Object.freeze({
    role: "embedding",
    label: "向量嵌入",
    provider: "ollama",
    model: "bge-m3",
    dimension: 1024,
    baseUrl: "http://127.0.0.1:11434",
    notes: "本机 Ollama；需先执行 ollama pull bge-m3",
  }),
  reranker: Object.freeze({
    role: "reranker",
    label: "精排",
    provider: "local",
    model: "BAAI/bge-reranker-v2-m3",
    notes: "Ollama 无 rerank，使用本地 FlagEmbedding",
  }),
  semanticLlm: Object.freeze({
    role: "semantic_llm",
    label: "语义推理",
    provider: "deepseek",
    model: "deepseek-chat",
  }),
  expertLlm: Object.freeze({
    role: "expert_llm",
    label: "专家推理",
    provider: "deepseek",
    model: "deepseek-chat",
  }),
} as const)

export type FrontendModelSlot =
  | typeof modelsConfig.embedding
  | typeof modelsConfig.reranker
  | typeof modelsConfig.semanticLlm
  | typeof modelsConfig.expertLlm

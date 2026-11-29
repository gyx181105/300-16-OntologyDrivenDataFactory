# ADR-003 KEE 职责边界与数据分层
- 状态：Accepted for V0.1 planning
- 日期：2026-11-29

## KEE/ODGE 分工
KEE = 通用知识工程底座，管理 Class/Relation/Rule、本体版本、术语与知识图谱；ODGE = 消费知识服务、发现字段与概念映射、执行治理、回传知识演化提案。ODGE 不复制完整本体管理产品。

## 存储与可替换性
- 元数据/权限/审核/状态：SQLite（后续 PostgreSQL）。
- 原始及中间业务数据：本机授权存储、DuckDB/Parquet（后续湖仓）。
- 模型推理：llama.cpp/OpenAI-compatible adapter；模型可以不可用，但不得伪造结果。
- 本体：本地 Provider 先行，后续接 KEE 服务，均遵守统一接口。
- 原始层永不覆盖，输出/异常均通过版本化快照追溯。

## 后续触发
多机构部署、高数据量、治理任务高并发时，再演进数据库/任务队列与对象存储。

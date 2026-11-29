# ADR-002 SIR 与 GIR 双中间表示
- 状态：Accepted for V0.1 planning
- 日期：2026-11-29

## 决策
定义 SIR（Semantic Intermediate Representation）与 GIR（Governance Intermediate Representation）两套互相链接、各自版本化的结构。

SIR 记录字段/实体/概念/上下文/时间与来源，回答「数据是什么」。GIR 是批准过的受控算子组成的执行计划，回答「如何治理数据」。

## 理由
- 将推理不确定性隔离在候选映射与规划阶段。
- 编译器可静态验证算子、类型与单位；执行层无需理解 LLM 原文。
- 可保留原始证据、审核、结果快照与失败原因，实现复现和追溯。
- 支持将同一语义规则编译至 DuckDB、Polars 等执行后端。

## 实施要点
定义JSON Schema/Pydantic；契约包含版本、来源、证据、人工审核状态。未知概念/不兼容单位进入阻断或人工审核；GIR不得包含任意Python/SQL字符串。任何修改都须维护向后兼容或提供迁移。

## 不采用
单一超大JSON直接从语义推断到执行：边界不清晰，难做类型/审核/审计。

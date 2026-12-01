# 整表本体 → GIR 晋升设计

**状态：** 已批准（方案 A）  
**日期：** 2026-12-01

## 目标
将「识别与审核」中已确认的字段映射晋升为 GIR 可消费的审核记录与默认概念策略，打通 03→04。

## 方案
1. `POST .../table-ontology/draft/promote-to-gir`
2. 读取已保存草案；仅处理 `confirmed` 且语义完整的字段
3. 按标签/别名对齐项目当前 `OntologySnapshot`；未命中则把草案概念并入**同一本地版本文件**（扩展 `physical_types`，不强制改 project 绑定）
4. 写入 `MappingFeedback`（`decision=correct`），与 cognitive 审核同形
5. 返回默认 `ConceptPolicy[]`（`normalize=trim` + `required=true`）供 GIR 页预填
6. 前端「确认并进入治理」：先保存草案 → promote → `/gir-v2` 带上策略种子

## 非目标
新算子、自动执行、改写 GIR 编译器、独立 draft 绑定通道。

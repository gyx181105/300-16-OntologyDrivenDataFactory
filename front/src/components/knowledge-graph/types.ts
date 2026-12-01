/** 知识图谱显示层最小数据契约（对齐 KEE GraphNode / GraphEdge 常用字段）。 */

export interface KgName {
  name: string;
  /** 来源条数，侧栏 Names 右侧显示 */
  sources?: number;
}

export interface KgNode {
  id: string;
  name: string;
  type_key?: string | null;
  type_label?: string | null;
  /** 消歧后缀，如「归档状态」 */
  disambiguator?: string | null;
  color: string;
  shape?: "circle" | "square";
  degree?: number;
  /** 多名；>1 时侧栏 Relations 顶上出 Names 节 */
  names?: KgName[];
}

export interface KgEdge {
  id: string;
  source: string;
  target: string;
  label?: string | null;
  predicate?: string | null;
  /** 名字来自原文，非本体关系 */
  inferred?: boolean;
  /** 推理推出的边 */
  derived?: boolean;
  contested?: boolean;
  blocked?: boolean;
  /** 展示用时间，如 as of 2017-02-15 */
  as_of?: string | null;
}

export type LayoutMode = "force" | "circular" | "pack";

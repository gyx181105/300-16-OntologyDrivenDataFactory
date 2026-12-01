/** 底座公用：清洗质量评估报告的数据契约（不依赖具体业务模块） */

export type QualityTaskStatus = "idle" | "running" | "succeeded" | "failed";

export type QualityReportSubject = {
  id: string;
  label: string;
  /** 下拉分组，如「业务明细」「主数据」 */
  group?: string;
};

export type QualityFailure = {
  testName: string;
  failCount: number | null;
  human: string;
};

export type QualityStepView = {
  id: string;
  title: string;
  blurb: string;
  dbtHint: string;
  detailLines?: string[];
};

export type QualityBatchStep = {
  name: string;
  state: string;
  seconds?: number | null;
  summary?: string | null;
};

/** 声明型检测（dbt test / 规则库条目等） */
export type QualityDeclaredTest = {
  name: string;
  type: string;
  column?: string | null;
};

/**
 * 底座公用：八维质量评估报告（+ 清洗效果 / 执行可靠性过程指标）。
 * 清洗、汇聚、标准化等场景通过 props 注入对象清单与检测结果即可复用。
 */
export {
  QualityReport,
  QUALITY_DIMS,
  type QualityReportProps,
} from "./quality-report";
export type {
  QualityBatchStep,
  QualityDeclaredTest,
  QualityFailure,
  QualityReportSubject,
  QualityStepView,
  QualityTaskStatus,
} from "./types";

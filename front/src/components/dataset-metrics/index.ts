/**
 * Shared Dataset Metrics UI suite for Training Dataset Analytics.
 *
 * Usage:
 *   import { MetricStatGrid, SplitStack, QualityChecks, MissingMatrix, UnconfiguredState } from "@/components/dataset-metrics"
 */
export type { MetricsSnapshot, MetricsAvailability, QualityCheck } from "./types"
export { MetricStatGrid, type MetricStatItem } from "./MetricStatGrid"
export { SplitStack } from "./SplitStack"
export { QualityChecks } from "./QualityChecks"
export { SampleFunnel } from "./SampleFunnel"
export { MissingMatrix } from "./MissingMatrix"
export { UnconfiguredState } from "./UnconfiguredState"
export { AnalyticsOverviewHeader } from "./AnalyticsOverviewHeader"
export {
  FeatureDistributionPanel,
  type FeatureDistribution,
  type FeatureCatalogItem,
} from "./FeatureDistributionPanel"

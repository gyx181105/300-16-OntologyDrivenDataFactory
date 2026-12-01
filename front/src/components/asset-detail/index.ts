/**
 * 底座公用：数据资产详情模块集合。
 * 列表页点进详情、治理回流预览等场景均可复用。
 */
export { AssetDetail } from "./AssetDetail"
export { AssetDetailHeader } from "./AssetDetailHeader"
export { AssetLineageSummary } from "./AssetLineageSummary"
export { AssetMetaSummary } from "./AssetMetaSummary"
export { AssetSchemaTable } from "./AssetSchemaTable"
export { formatRows, formatTime, shortId } from "./format"
export type {
  AssetLineage,
  AssetManifest,
  AssetSchemaField,
  AssetSummary,
} from "./types"

"use client";

import { useEffect, useMemo, useState, type ReactNode } from "react";
import {
  ClipboardCheck,
  GitBranch,
  Layers,
  Sparkles,
  Wrench,
} from "lucide-react";
import { Empty } from "@/components/ui/empty";
import { buttonVariants } from "@/components/ui/button";
import { StatusBadge } from "@/components/ui/status";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";
import { fmtNum } from "@/lib/format";
import { cn } from "@/lib/utils";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  PolarAngleAxis,
  PolarGrid,
  Radar,
  RadarChart,
  XAxis,
  YAxis,
} from "recharts";
import type {
  QualityBatchStep,
  QualityDeclaredTest,
  QualityFailure,
  QualityReportSubject,
  QualityStepView,
  QualityTaskStatus,
} from "./types";
import { formatDuration, formatIso, formatScore, shortTestType, statusLabel } from "./format";

export type {
  QualityBatchStep,
  QualityDeclaredTest,
  QualityFailure,
  QualityReportSubject,
  QualityStepView,
  QualityTaskStatus,
} from "./types";

/** 八维质量（数据好不好） */
export const QUALITY_DIMS = [
  { id: "completeness", label: "完整性", en: "Completeness", hint: "空值率、必填覆盖" },
  { id: "accuracy", label: "准确性", en: "Accuracy", hint: "数值与业务事实" },
  { id: "consistency", label: "一致性", en: "Consistency", hint: "跨表跨系统一致" },
  { id: "uniqueness", label: "唯一性", en: "Uniqueness", hint: "主键与实体去重" },
  { id: "validity", label: "有效性", en: "Validity", hint: "格式类型取值范围" },
  { id: "timeliness", label: "及时性", en: "Timeliness", hint: "延迟与更新时效" },
  { id: "referential", label: "关联完整性", en: "Referential Integrity", hint: "主外键与孤儿记录" },
  { id: "conformity", label: "标准符合性", en: "Conformity", hint: "字典编码标准映射" },
] as const;

type DimId = (typeof QUALITY_DIMS)[number]["id"];

type RuleStatus = "pass" | "fail" | "idle";

type RuleRow = {
  id: string;
  title: string;
  dim: DimId;
  dimLabel: string;
  type: string;
  column: string;
  status: RuleStatus;
  failCount: number | null;
  human?: string;
};

type DimScore = {
  id: DimId;
  label: string;
  before: number | null;
  after: number | null;
  covered: boolean;
  ruleCount: number;
  failCount: number;
};

const BASELINE_PREFIX = "df.quality-report.baseline.v1:";
const LEGACY_BASELINE_PREFIX = "df.cq2.clean-quality-baseline.v1:";

type BaselineSnap = {
  overall: number;
  dims: Partial<Record<DimId, number>>;
  at: string;
};

const AXIS = { axisLine: false, tickLine: false, tickMargin: 8 } as const;

function mapTestToDim(raw: string, column = ""): DimId {
  const t = `${raw} ${column}`.toLowerCase();
  if (t.includes("relationship") || t.includes("关联") || t.includes("orphan")) return "referential";
  if (t.includes("unique") || t.includes("唯一") || t.includes("去重")) return "uniqueness";
  if (t.includes("not_null") || t.includes("非空") || t.includes("缺失") || t.includes("completeness")) return "completeness";
  if (t.includes("freshness") || t.includes("时效") || t.includes("及时") || t.includes("延迟")) return "timeliness";
  if (t.includes("icd") || t.includes("字典") || t.includes("编码") || t.includes("map_") || t.includes("标准") || t.includes("conform"))
    return "conformity";
  if (t.includes("accepted") || t.includes("允许") || t.includes("格式") || t.includes("valid")) return "validity";
  if (t.includes("consist") || t.includes("一致") || t.includes("冲突")) return "consistency";
  if (t.includes("accur") || t.includes("准确") || t.includes("不符")) return "accuracy";
  if (t.includes("accepted_values")) return "validity";
  return "validity";
}

function matchFailure(row: { type: string; column: string; title: string }, failures: QualityFailure[]) {
  return failures.find((f) => {
    const name = f.testName.toLowerCase();
    if (row.column && name.includes(row.column.toLowerCase())) return true;
    if (row.type !== "other" && name.includes(row.type)) return true;
    if (row.title && f.human.includes(row.title.replace(/^校验\s*/, ""))) return true;
    return false;
  });
}

function buildRules(
  declaredTests: QualityDeclaredTest[] | null | undefined,
  qualitySteps: QualityStepView[],
  failures: QualityFailure[],
  taskStatus: QualityTaskStatus,
): RuleRow[] {
  const ran = taskStatus === "succeeded" || taskStatus === "failed";

  if (declaredTests?.length) {
    return declaredTests.map((t, i) => {
      const type = (t.type || t.name || "").toLowerCase();
      const column = t.column ?? "";
      const dim = mapTestToDim(type, column);
      const hit = matchFailure({ type, column, title: t.name }, failures);
      let status: RuleStatus = "idle";
      if (ran) status = hit ? "fail" : "pass";
      return {
        id: `${t.name}-${i}`,
        title: column ? `${column}` : t.name,
        dim,
        dimLabel: QUALITY_DIMS.find((d) => d.id === dim)?.label ?? dim,
        type,
        column,
        status,
        failCount: hit?.failCount ?? null,
        human: hit?.human,
      };
    });
  }

  return qualitySteps.map((s) => {
    const blob = `${s.title} ${s.dbtHint} ${s.blurb}`;
    const type = blob.toLowerCase();
    const column = /字段\s+(\S+)/.exec(s.blurb)?.[1] ?? "";
    const dim = mapTestToDim(blob, column);
    const hit = matchFailure({ type, column, title: s.title }, failures);
    let status: RuleStatus = "idle";
    if (ran) status = hit ? "fail" : "pass";
    return {
      id: s.id,
      title: s.title,
      dim,
      dimLabel: QUALITY_DIMS.find((d) => d.id === dim)?.label ?? dim,
      type,
      column,
      status,
      failCount: hit?.failCount ?? null,
      human: hit?.human,
    };
  });
}

function scoreFromRules(rules: RuleRow[], ran: boolean): { dims: DimScore[]; overall: number | null } {
  const dims: DimScore[] = QUALITY_DIMS.map((d) => {
    const subset = rules.filter((r) => r.dim === d.id);
    const covered = subset.length > 0;
    if (!covered || !ran) {
      return { id: d.id, label: d.label, before: null, after: null, covered, ruleCount: subset.length, failCount: 0 };
    }
    const fails = subset.filter((r) => r.status === "fail").length;
    const after = Math.round(((subset.length - fails) / subset.length) * 1000) / 10;
    return {
      id: d.id,
      label: d.label,
      before: null,
      after,
      covered: true,
      ruleCount: subset.length,
      failCount: fails,
    };
  });

  const covered = dims.filter((d) => d.covered && d.after != null);
  const overall =
    covered.length > 0
      ? Math.round((covered.reduce((s, d) => s + (d.after as number), 0) / covered.length) * 10) / 10
      : null;
  return { dims, overall };
}

function baselineKey(scope: string, subjectId: string) {
  return `${scope}:${subjectId}`;
}

function loadBaseline(scope: string, subjectId: string): BaselineSnap | null {
  if (typeof window === "undefined" || !subjectId) return null;
  const key = baselineKey(scope, subjectId);
  try {
    const raw =
      window.localStorage.getItem(BASELINE_PREFIX + key) ??
      window.localStorage.getItem(LEGACY_BASELINE_PREFIX + subjectId);
    if (!raw) return null;
    return JSON.parse(raw) as BaselineSnap;
  } catch {
    return null;
  }
}

function saveBaseline(scope: string, subjectId: string, snap: BaselineSnap) {
  if (typeof window === "undefined" || !subjectId) return;
  window.localStorage.setItem(BASELINE_PREFIX + baselineKey(scope, subjectId), JSON.stringify(snap));
}

function parseStepStats(summary?: string | null) {
  if (!summary) return null;
  const pass = /PASS\s*=\s*(\d+)/i.exec(summary);
  const warn = /WARN\s*=\s*(\d+)/i.exec(summary);
  const error = /ERROR\s*=\s*(\d+)/i.exec(summary);
  if (!pass && !warn && !error) return null;
  return {
    pass: pass ? Number(pass[1]) : 0,
    warn: warn ? Number(warn[1]) : 0,
    error: error ? Number(error[1]) : 0,
  };
}

export type QualityReportProps = {
  /** 可评估对象（模型 / 数据集 / 主题等） */
  subjects: QualityReportSubject[];
  subjectId: string;
  onSelectSubject: (id: string) => void;
  /** 页头主标题片段，如业务对象名 */
  objectLabel?: string | null;
  /** 报告场景名，默认「质量评估」 */
  reportTitle?: string;
  toolchainName?: string | null;
  /** 声明的检测规则（如 dbt tests）；优先于 qualitySteps */
  declaredTests?: QualityDeclaredTest[] | null;
  detailBusy?: boolean;
  qualitySteps?: QualityStepView[];
  failures?: QualityFailure[];
  taskStatus?: QualityTaskStatus;
  wallMs?: number | null;
  failedAt?: string | null;
  taskLabel?: string | null;
  batchSteps?: QualityBatchStep[];
  pipelineVersion?: string | null;
  /** localStorage 基线命名空间，区分清洗 / 汇聚等场景 */
  baselineScope?: string;
  evidenceEmptyHint?: string;
  onOpenEvidence?: () => void;
  evidenceActionLabel?: string;
};

export function QualityReport({
  subjects,
  subjectId,
  onSelectSubject,
  objectLabel = null,
  reportTitle = "质量评估",
  toolchainName = null,
  declaredTests = null,
  detailBusy = false,
  qualitySteps = [],
  failures = [],
  taskStatus = "idle",
  wallMs = null,
  failedAt = null,
  taskLabel = null,
  batchSteps = [],
  pipelineVersion = null,
  baselineScope = "default",
  evidenceEmptyHint = "尚无步骤记录。执行相关作业后，此处展示逐步证据。",
  onOpenEvidence,
  evidenceActionLabel = "查看执行证据",
}: QualityReportProps) {
  const [baseline, setBaseline] = useState<BaselineSnap | null>(null);

  useEffect(() => {
    setBaseline(loadBaseline(baselineScope, subjectId));
  }, [baselineScope, subjectId]);

  const rules = useMemo(
    () => buildRules(declaredTests, qualitySteps, failures, taskStatus),
    [declaredTests, qualitySteps, failures, taskStatus],
  );

  const ran = taskStatus === "succeeded" || taskStatus === "failed";
  const scored = useMemo(() => scoreFromRules(rules, ran), [rules, ran]);

  const dims: DimScore[] = useMemo(() => {
    return scored.dims.map((d) => ({
      ...d,
      before: baseline?.dims[d.id] ?? null,
    }));
  }, [scored.dims, baseline]);

  const afterOverall = scored.overall;
  const beforeOverall = baseline?.overall ?? null;
  const lift =
    afterOverall != null && beforeOverall != null
      ? Math.round((afterOverall - beforeOverall) * 10) / 10
      : null;

  // 跑完后把本轮「后」写入基线，供下次对比（本页展示仍用进入时的 baseline 作「前」）
  useEffect(() => {
    if (!ran || afterOverall == null || !subjectId) return;
    const dimScores = Object.fromEntries(
      scored.dims.filter((d) => d.after != null).map((d) => [d.id, d.after as number]),
    );
    const snap: BaselineSnap = {
      overall: afterOverall,
      dims: dimScores,
      at: new Date().toISOString(),
    };
    const prev = loadBaseline(baselineScope, subjectId);
    if (prev && Math.abs(prev.overall - afterOverall) < 0.05) return;
    saveBaseline(baselineScope, subjectId, snap);
  }, [ran, afterOverall, subjectId, baselineScope, scored.dims]);

  const coveredCount = dims.filter((d) => d.covered).length;

  const radarData = dims.map((d) => ({
    dim: d.label,
    before: d.before ?? 0,
    after: d.after ?? 0,
    fullMark: 100,
  }));

  const compareBars = dims.map((d) => ({
    name: d.label,
    before: d.before,
    after: d.after,
    covered: d.covered,
  }));

  const compareConfig: ChartConfig = {
    before: { label: "清洗前", color: "var(--chart-4)" },
    after: { label: "清洗后", color: "var(--chart-2)" },
  };

  const radarConfig: ChartConfig = {
    before: { label: "清洗前", color: "var(--chart-4)" },
    after: { label: "清洗后", color: "var(--chart-2)" },
  };

  const qualityStep = batchSteps.find((s) => s.name.includes("质量"));
  const modelStep = batchSteps.find((s) => s.name.includes("建模"));
  const qualityStats = parseStepStats(qualityStep?.summary);
  const modelStats = parseStepStats(modelStep?.summary);

  const failRows = failures.reduce((s, f) => s + (f.failCount ?? 0), 0);
  const nodeTotal = batchSteps.length;
  const nodeOk = batchSteps.filter((s) => s.state === "done" || s.state === "warn").length;
  const nodeFail = batchSteps.filter((s) => s.state === "failed").length;
  const nodeSkip = batchSteps.filter((s) => s.seconds === 0 && (s.summary?.includes("跳过") || s.state === "done")).length;

  const dimFailBars = dims
    .filter((d) => d.covered)
    .map((d) => ({
      name: d.label,
      rules: d.ruleCount,
      fails: d.failCount,
    }));

  const dimFailConfig: ChartConfig = {
    rules: { label: "规则数", color: "var(--chart-1)" },
    fails: { label: "失败规则", color: "var(--chart-5)" },
  };

  return (
    <div className="space-y-4">
      {/* 对象选择 */}
      <div className="flex flex-wrap items-end justify-between gap-3 rounded-xl border border-border bg-card p-3">
        <div className="min-w-[220px] flex-1 space-y-1">
          <label className="type-caption text-muted-foreground">评估对象</label>
          {!subjects.length ? (
            <div className="flex h-9 items-center rounded-lg border border-border px-3 text-sm text-muted-foreground">
              加载评估对象…
            </div>
          ) : (
            <select
              className="flex h-9 w-full max-w-md rounded-lg border border-border bg-background px-3 text-sm outline-none"
              value={subjectId}
              onChange={(e) => onSelectSubject(e.target.value)}
            >
              {subjectGroups(subjects).map((g) => (
                <optgroup key={g.label} label={g.label}>
                  {g.items.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.label}
                    </option>
                  ))}
                </optgroup>
              ))}
            </select>
          )}
        </div>
        <div className="space-y-0.5 text-right">
          <p className="type-title">
            {(objectLabel || subjectId || "未选对象")} · {reportTitle}
          </p>
          <p className="type-caption text-muted-foreground">
            工具链 {toolchainName ?? "—"}
            {pipelineVersion ? ` · ${pipelineVersion}` : ""}
            {taskLabel ? ` · ${taskLabel}` : ""}
          </p>
        </div>
      </div>

      {/* —— 01 总体质量 —— */}
      <LayerHeader
        index="01"
        title="总体质量"
        subtitle="八维评分 · 清洗前后对比 · 仅对已覆盖检测的维度计分"
        icon={<Sparkles size={14} />}
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
        <ScoreHero label="清洗前质量得分" value={beforeOverall} hint={baseline?.at ? `基线 ${formatIso(baseline.at)}` : "尚无历史基线，本轮跑完后写入"} />
        <ScoreHero label="清洗后质量得分" value={afterOverall} hint={ran ? `已覆盖 ${coveredCount}/8 维` : "执行后按规则通过率计算"} tone="after" />
        <ScoreHero
          label="得分提升"
          value={lift}
          hint={lift == null ? "需有清洗前基线才能对比" : lift >= 0 ? "正向提升" : "较基线下降，请核对剔除/隔离"}
          suffix="分"
          tone={lift == null ? "neutral" : lift >= 0 ? "up" : "down"}
        />
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <section className="rounded-xl border border-border bg-card p-4">
          <h3 className="type-title mb-1">八维质量雷达</h3>
          <p className="mb-3 type-caption text-muted-foreground">未覆盖维度记 0 仅作占位，不计入总分</p>
          {!ran && !baseline ? (
            <Empty>执行清洗后生成雷达图</Empty>
          ) : (
            <ChartContainer config={radarConfig} className="mx-auto aspect-square h-64 w-full max-w-md" aria-label="八维质量雷达">
              <RadarChart data={radarData} cx="50%" cy="50%" outerRadius="70%">
                <PolarGrid />
                <PolarAngleAxis dataKey="dim" tick={{ fontSize: 11 }} />
                <ChartTooltip content={<ChartTooltipContent />} />
                {baseline ? (
                  <Radar
                    name="清洗前"
                    dataKey="before"
                    stroke="var(--color-before)"
                    fill="var(--color-before)"
                    fillOpacity={0.12}
                    strokeWidth={1.5}
                    isAnimationActive={false}
                  />
                ) : null}
                <Radar
                  name="清洗后"
                  dataKey="after"
                  stroke="var(--color-after)"
                  fill="var(--color-after)"
                  fillOpacity={0.2}
                  strokeWidth={2}
                  isAnimationActive={false}
                />
                <Legend />
              </RadarChart>
            </ChartContainer>
          )}
        </section>

        <section className="rounded-xl border border-border bg-card p-4">
          <h3 className="type-title mb-1">八维对比</h3>
          <p className="mb-3 type-caption text-muted-foreground">按维度规则通过率计分，非简单字段平均</p>
          <div className="space-y-2">
            {dims.map((d) => (
              <div key={d.id} className="grid grid-cols-[5.5rem_1fr_auto] items-center gap-2">
                <span className="type-caption text-muted-foreground" title={QUALITY_DIMS.find((x) => x.id === d.id)?.hint}>
                  {d.label}
                </span>
                <div className="h-2 overflow-hidden rounded-full bg-muted">
                  <div
                    className="h-full rounded-full bg-[var(--chart-2)]"
                    style={{ width: `${d.after ?? 0}%` }}
                  />
                </div>
                <span className="w-24 text-right font-mono text-[11px] tabular-nums text-muted-foreground">
                  {!d.covered ? (
                    <span className="text-muted-foreground/70">未覆盖</span>
                  ) : (
                    <>
                      {d.before != null ? `${formatScore(d.before)} → ` : ""}
                      <span className="text-foreground">{d.after != null ? formatScore(d.after) : "—"}</span>
                    </>
                  )}
                </span>
              </div>
            ))}
          </div>
        </section>
      </div>

      {ran ? (
        <section className="rounded-xl border border-border bg-card p-4">
          <h3 className="type-title mb-3">清洗前后柱对比</h3>
          <ChartContainer config={compareConfig} className="aspect-auto h-52 w-full" aria-label="八维柱对比">
            <BarChart
              accessibilityLayer
              data={compareBars.filter((d) => d.covered)}
              margin={{ left: -4, right: 8, top: 8 }}
            >
              <CartesianGrid vertical={false} />
              <XAxis dataKey="name" {...AXIS} tick={{ fontSize: 11 }} />
              <YAxis domain={[0, 100]} width={28} {...AXIS} />
              <ChartTooltip content={<ChartTooltipContent />} />
              <Legend />
              <Bar dataKey="before" fill="var(--color-before)" radius={[4, 4, 0, 0]} barSize={14} isAnimationActive={false} />
              <Bar dataKey="after" fill="var(--color-after)" radius={[4, 4, 0, 0]} barSize={14} isAnimationActive={false} />
            </BarChart>
          </ChartContainer>
        </section>
      ) : null}

      {/* —— 02 字段与规则 —— */}
      <LayerHeader
        index="02"
        title="字段与规则质量"
        subtitle="规则通过率 · 异常类型 · 影响记录数"
        icon={<ClipboardCheck size={14} />}
      />

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-2">
        <section className="rounded-xl border border-border bg-card p-4">
          <h3 className="type-title mb-3">维度规则负荷</h3>
          {!dimFailBars.length ? (
            <Empty>暂无已映射规则</Empty>
          ) : (
            <ChartContainer config={dimFailConfig} className="aspect-auto h-48 w-full" aria-label="维度规则负荷">
              <BarChart accessibilityLayer data={dimFailBars} margin={{ left: -4, right: 4, top: 8 }}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="name" {...AXIS} tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} width={28} {...AXIS} />
                <ChartTooltip content={<ChartTooltipContent />} />
                <Bar dataKey="rules" fill="var(--color-rules)" radius={[4, 4, 0, 0]} barSize={16} isAnimationActive={false} />
                <Bar dataKey="fails" fill="var(--color-fails)" radius={[4, 4, 0, 0]} barSize={16} isAnimationActive={false} />
              </BarChart>
            </ChartContainer>
          )}
        </section>
        <section className="rounded-xl border border-border bg-card p-4">
          <h3 className="type-title mb-3">本轮摘要</h3>
          <dl className="grid grid-cols-2 gap-3 text-sm">
            <Stat dt="规则总数" dd={String(rules.length)} />
            <Stat dt="本轮失败规则" dd={ran ? String(rules.filter((r) => r.status === "fail").length) : "—"} />
            <Stat dt="失败影响行（合计）" dd={failRows > 0 ? fmtNum(failRows) : ran ? "0" : "—"} />
            <Stat dt="质量步骤" dd={qualityStats ? `PASS ${qualityStats.pass} / ERR ${qualityStats.error}` : "—"} />
          </dl>
          {failures.length && onOpenEvidence ? (
            <button
              type="button"
              className={cn(buttonVariants({ variant: "outline", size: "sm" }), "mt-3")}
              onClick={onOpenEvidence}
            >
              查看失败行抽样
            </button>
          ) : null}
        </section>
      </div>

      <section className="rounded-xl border border-border bg-card p-4">
        <h3 className="type-title mb-3">规则明细</h3>
        {!subjectId ? (
          <Empty>先选择评估对象</Empty>
        ) : detailBusy && !rules.length ? (
          <p className="text-sm text-muted-foreground">加载中…</p>
        ) : !rules.length ? (
          <Empty>该对象暂无检测规则，对应维度显示为未覆盖</Empty>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-left text-sm">
              <thead className="border-b border-border bg-muted/30 type-caption text-muted-foreground">
                <tr>
                  <th className="px-3 py-2 font-medium">质量维度</th>
                  <th className="px-3 py-2 font-medium">字段 / 规则</th>
                  <th className="px-3 py-2 font-medium">检测类型</th>
                  <th className="px-3 py-2 font-medium">本轮</th>
                  <th className="px-3 py-2 font-medium">影响行</th>
                  <th className="px-3 py-2 font-medium">说明</th>
                </tr>
              </thead>
              <tbody>
                {rules.map((r) => (
                  <tr
                    key={r.id}
                    className={cn(
                      "border-b border-border/70 last:border-0",
                      r.status === "fail" ? "bg-destructive/5" : "hover:bg-muted/30",
                    )}
                  >
                    <td className="px-3 py-2">
                      <span className="rounded bg-muted px-1.5 py-0.5 text-[11px]">{r.dimLabel}</span>
                    </td>
                    <td className="px-3 py-2 font-medium">{r.title}</td>
                    <td className="px-3 py-2 font-mono text-[11px] text-muted-foreground">{shortTestType(r.type)}</td>
                    <td className="px-3 py-2">
                      <StatusBadge tone={r.status === "fail" ? "danger" : r.status === "pass" ? "ok" : "neutral"}>
                        {r.status === "fail" ? "失败" : r.status === "pass" ? "通过" : "未跑"}
                      </StatusBadge>
                    </td>
                    <td className="px-3 py-2 tabular-nums text-muted-foreground">
                      {r.failCount != null ? fmtNum(r.failCount) : "—"}
                    </td>
                    <td className="px-3 py-2 type-caption text-muted-foreground">{r.human || "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {/* —— 03 清洗效果（过程指标，不计入八维） —— */}
      <LayerHeader
        index="03"
        title="清洗效果"
        subtitle="过程指标 · 不计入八维质量分 · 防止靠删数抬分"
        icon={<Wrench size={14} />}
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard label="失败规则数" value={ran ? String(rules.filter((r) => r.status === "fail").length) : "—"} hint="本轮未通过的质量规则" />
        <MetricCard label="异常影响行" value={failRows > 0 ? fmtNum(failRows) : ran ? "0" : "—"} hint="dbt 测试失败行合计（非删除行）" />
        <MetricCard
          label="建模检查"
          value={modelStats ? `${modelStats.pass} 通过` : "—"}
          hint={modelStats ? `WARN ${modelStats.warn} · ERROR ${modelStats.error}` : "来自建模步骤摘要"}
        />
        <MetricCard
          label="质量检查"
          value={qualityStats ? `${qualityStats.pass} 通过` : "—"}
          hint={qualityStats ? `WARN ${qualityStats.warn} · ERROR ${qualityStats.error}` : "来自质量步骤摘要"}
        />
        <MetricCard
          label="数据保留提示"
          value="需仓内对照"
          hint="输入/输出/剔除/隔离行数需清洗作业回写后展示，避免删数抬分"
        />
        <MetricCard
          label="修复 / 去重 / 隔离"
          value="待作业回写"
          hint="清洗算子产出计数接入后在此展示"
        />
      </div>

      {/* —— 04 执行与证据 —— */}
      <LayerHeader
        index="04"
        title="执行与证据"
        subtitle="执行可靠性 · 工具链与规则版本 · 问题追溯"
        icon={<GitBranch size={14} />}
      />

      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <MetricCard label="执行耗时" value={wallMs != null ? formatDuration(wallMs) : "—"} hint={failedAt ? `末步 ${failedAt}` : "本轮墙钟时间"} />
        <MetricCard
          label="节点成功率"
          value={nodeTotal ? `${Math.round((nodeOk / nodeTotal) * 100)}%` : "—"}
          hint={`${nodeOk} 成功 · ${nodeFail} 失败 · ${nodeSkip} 跳过 / 共 ${nodeTotal || "—"}`}
        />
        <MetricCard
          label="规则覆盖率"
          value={`${coveredCount}/8 维`}
          hint={`${rules.length} 条检测规则映射到质量维度`}
        />
        <MetricCard label="跑批状态" value={statusLabel(taskStatus)} hint={taskLabel ?? "无任务标签"} />
        <MetricCard label="评估对象" value={subjectId || "—"} hint={objectLabel ?? ""} mono />
        <MetricCard label="工具链" value={toolchainName || "—"} hint={pipelineVersion ? `版本 ${pipelineVersion}` : "本机编排"} />
      </div>

      <section className="rounded-xl border border-border bg-card p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="type-title flex items-center gap-2">
            <Layers size={14} />
            执行步骤证据
          </h3>
          {onOpenEvidence ? (
            <button type="button" className={buttonVariants({ variant: "outline", size: "sm" })} onClick={onOpenEvidence}>
              {evidenceActionLabel}
            </button>
          ) : null}
        </div>
        {!batchSteps.length ? (
          <p className="type-body text-muted-foreground">{evidenceEmptyHint}</p>
        ) : (
          <ol className="space-y-1.5">
            {batchSteps.map((s, i) => (
              <li
                key={`${s.name}-${i}`}
                className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-border/70 px-3 py-2 text-sm"
              >
                <div className="min-w-0">
                  <span className="type-caption text-muted-foreground mr-2">{i + 1}</span>
                  <span className="font-medium">{s.name}</span>
                  {s.summary ? <span className="ml-2 type-caption text-muted-foreground">{s.summary}</span> : null}
                </div>
                <div className="flex items-center gap-2">
                  {s.seconds != null ? (
                    <span className="font-mono text-[11px] text-muted-foreground">{formatDuration(Math.round(s.seconds * 1000))}</span>
                  ) : null}
                  <StatusBadge
                    tone={s.state === "failed" ? "danger" : s.state === "done" || s.state === "warn" ? "ok" : "neutral"}
                  >
                    {s.state === "failed" ? "失败" : s.state === "done" ? "完成" : s.state === "warn" ? "警告" : s.state}
                  </StatusBadge>
                </div>
              </li>
            ))}
          </ol>
        )}
      </section>

      <p className="type-caption text-muted-foreground">
        总分 = 已覆盖维度得分的加权均值（当前等权）。未覆盖维度不参与平均。清洗效果与执行可靠性为过程指标，不并入八维得分。
      </p>
    </div>
  );
}

function LayerHeader({
  index,
  title,
  subtitle,
  icon,
}: {
  index: string;
  title: string;
  subtitle: string;
  icon: ReactNode;
}) {
  return (
    <div className="flex flex-wrap items-end gap-3 border-b border-border pb-2 pt-1">
      <span className="font-mono text-[11px] text-muted-foreground">{index}</span>
      <h2 className="type-title flex items-center gap-1.5">
        {icon}
        {title}
      </h2>
      <p className="type-caption text-muted-foreground">{subtitle}</p>
    </div>
  );
}

function ScoreHero({
  label,
  value,
  hint,
  suffix,
  tone = "neutral",
}: {
  label: string;
  value: number | null;
  hint: string;
  suffix?: string;
  tone?: "neutral" | "after" | "up" | "down";
}) {
  return (
    <div className="rounded-xl border border-border bg-card px-4 py-4">
      <div className="type-caption text-muted-foreground">{label}</div>
      <div
        className={cn(
          "mt-1 font-semibold tabular-nums tracking-tight",
          "text-[28px] leading-none",
          tone === "after" && value != null ? "text-emerald-600 dark:text-emerald-400" : null,
          tone === "up" ? "text-emerald-600 dark:text-emerald-400" : null,
          tone === "down" ? "text-destructive" : null,
        )}
      >
        {value == null ? "—" : value > 0 && tone === "up" ? `+${formatScore(value)}` : formatScore(value)}
        {value != null && suffix ? <span className="ml-1 type-caption font-normal text-muted-foreground">{suffix}</span> : null}
      </div>
      <div className="mt-2 type-caption text-muted-foreground">{hint}</div>
    </div>
  );
}

function MetricCard({
  label,
  value,
  hint,
  mono,
}: {
  label: string;
  value: string;
  hint: string;
  mono?: boolean;
}) {
  return (
    <div className="rounded-xl border border-border bg-card px-4 py-3">
      <div className="type-caption text-muted-foreground">{label}</div>
      <div className={cn("type-stat mt-1 font-semibold", mono && "font-mono text-[13px]")}>{value}</div>
      <div className="mt-0.5 type-caption text-muted-foreground">{hint}</div>
    </div>
  );
}

function Stat({ dt, dd }: { dt: string; dd: string }) {
  return (
    <div>
      <dt className="type-caption text-muted-foreground">{dt}</dt>
      <dd className="type-title mt-0.5">{dd}</dd>
    </div>
  );
}

function subjectGroups(subjects: QualityReportSubject[]) {
  const map = new Map<string, QualityReportSubject[]>();
  for (const s of subjects) {
    const g = s.group || "全部";
    const list = map.get(g) ?? [];
    list.push(s);
    map.set(g, list);
  }
  return [...map.entries()].map(([label, items]) => ({ label, items }));
}

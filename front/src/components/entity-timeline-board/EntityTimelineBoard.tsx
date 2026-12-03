import { useMemo, useState, type ReactNode } from "react"

/** Normalized records for the shared entity timeline board. */
export type TimelineBoardRecord = {
  field_id: string
  label: string
  kind: string
  value: string | number | boolean
  date: string | null
  anchor_date?: string | null
  relative_day: number | null
  phase: string | null
  source_row?: number
  /** Force highlight on event axis (e.g. from AI brief). */
  highlight?: boolean
}

type RecordRow = TimelineBoardRecord

const PHASE_ORDER = [
  "baseline",
  "preoperative",
  "treatment",
  "postoperative",
  "followup",
] as const
const PHASE_LABEL: Record<string, string> = {
  baseline: "基线",
  preoperative: "治疗前",
  treatment: "治疗期",
  postoperative: "恢复期",
  followup: "稳定期",
}
const PHASE_FILL: Record<string, { bg: string; fg: string; stroke: string }> = {
  baseline: {
    bg: "rgba(100,116,139,.35)",
    fg: "#e2e8f0",
    stroke: "rgba(148,163,184,.55)",
  },
  preoperative: {
    bg: "rgba(14,165,233,.32)",
    fg: "#bae6fd",
    stroke: "rgba(56,189,248,.55)",
  },
  treatment: {
    bg: "rgba(244,63,94,.34)",
    fg: "#fecdd3",
    stroke: "rgba(251,113,133,.6)",
  },
  postoperative: {
    bg: "rgba(20,184,166,.32)",
    fg: "#99f6e4",
    stroke: "rgba(45,212,191,.55)",
  },
  followup: {
    bg: "rgba(129,140,248,.34)",
    fg: "#c7d2fe",
    stroke: "rgba(165,180,252,.6)",
  },
  _none: {
    bg: "rgba(148,163,184,.22)",
    fg: "#cbd5e1",
    stroke: "rgba(148,163,184,.4)",
  },
}

/** Fallback palette when phase is missing — keep adjacent bands distinct. */
const BAND_PALETTE = [
  { bg: "rgba(14,165,233,.32)", fg: "#bae6fd", stroke: "rgba(56,189,248,.55)" },
  { bg: "rgba(244,63,94,.34)", fg: "#fecdd3", stroke: "rgba(251,113,133,.6)" },
  { bg: "rgba(129,140,248,.34)", fg: "#c7d2fe", stroke: "rgba(165,180,252,.6)" },
  { bg: "rgba(20,184,166,.32)", fg: "#99f6e4", stroke: "rgba(45,212,191,.55)" },
  { bg: "rgba(251,146,60,.34)", fg: "#fed7aa", stroke: "rgba(251,146,60,.55)" },
  { bg: "rgba(232,121,249,.32)", fg: "#f5d0fe", stroke: "rgba(232,121,249,.55)" },
] as const

function bandColors(phase: string | null, index: number) {
  if (phase && phase !== "_none" && PHASE_FILL[phase]) return PHASE_FILL[phase]
  return BAND_PALETTE[index % BAND_PALETTE.length]
}

function phaseRank(p: string | null) {
  if (!p) return 99
  const i = PHASE_ORDER.indexOf(p as (typeof PHASE_ORDER)[number])
  return i < 0 ? 50 : i
}

function isNumeric(v: string | number | boolean): v is number {
  if (typeof v === "number" && Number.isFinite(v)) return true
  if (typeof v === "string" && v.trim() && !Number.isNaN(Number(v))) return true
  return false
}

function asNumber(v: string | number | boolean) {
  return typeof v === "number" ? v : Number(v)
}

function shortLabel(label: string) {
  const s = label.replace(/^基线_?|^术前_?|^术后_?|^随访_?/u, "").trim()
  return s.length > 10 ? s.slice(0, 10) : s
}

function eventTitle(label: string) {
  const s = label
    .replace(/^(基线|术前|术后|治疗前|治疗期|随访|稳定期)_?/u, "")
    .replace(/日期$/u, "")
    .trim() || label
  return s.length > 14 ? s.slice(0, 14) + "…" : s
}

function metricKey(label: string) {
  const stripped = label
    .replace(/^(基线|术前|术后|治疗前|治疗期|随访|稳定期|复查)_?/u, "")
    .replace(/^(preoperative|postoperative|treatment|followup|baseline)_?/i, "")
    .trim()
  const s = stripped || label
  // Merge phase-split / synonym lab labels into one series.
  if (/甲胎|\bafp\b/i.test(s)) return "甲胎蛋白"
  if (/丙氨酸氨基|谷丙转氨|\balt\b/i.test(s)) return "丙氨酸氨基转移酶"
  if (/天门冬氨酸氨基|天冬氨酸氨基|谷草转氨|\bast\b/i.test(s)) return "天门冬氨酸氨基转移酶"
  return s
}

function isHighlightEvent(label: string) {
  return /手术|surgery|切除|transplant|肝移植|入院|确诊|诊断/i.test(label)
}

/** Human-readable relative time; short courses keep D# like the demo board. */
function formatRelativeDay(day: number | null, date?: string | null) {
  if (day === null) return date || "时间未知"
  if (day === 0) return "D0"
  const abs = Math.abs(day)
  // Clinical episode within a year → compact D# (matches showcase mock).
  if (abs <= 366) return day < 0 ? `D-${abs}` : `D${abs}`
  const years = (abs / 365.25).toFixed(1)
  const span = day < 0 ? `提前约 ${years} 年` : `之后约 ${years} 年`
  return date ? `${span} · ${date}` : span
}

type AxisPoint = {
  key: string
  xLabel: string
  day: number | null
  rank: number
  label: string
  date?: string | null
  phase: string | null
  highlight: boolean
}

function uniqAxis(
  rows: {
    key: string
    xLabel: string
    day: number | null
    rank: number
    label: string
    date?: string | null
    phase: string | null
    highlight: boolean
    kind: string
  }[],
): AxisPoint[] {
  const events = rows.filter((d) => d.kind === "event")
  const use = events.length >= 2 ? events : rows
  const map = new Map<string, (typeof use)[0]>()
  for (const d of use) {
    const k = `${d.rank}:${d.label}`
    if (!map.has(k)) map.set(k, d)
  }
  return [...map.values()]
    .sort((a, b) => a.rank - b.rank)
    .map(({ kind: _k, ...p }) => ({
      ...p,
      xLabel: timeAxisLabel({
        day: p.day,
        date: p.date,
        phase: p.phase,
      }),
    }))
}

/** Prefer API relative days; else derive D# from earliest explicit date; else phase ordinal. */
function buildAxis(records: RecordRow[]): {
  points: AxisPoint[]
  mode: "relative" | "phase"
  maxDay: number
  note?: string
} {
  const withRel = records.filter((r) => r.relative_day !== null)
  if (withRel.length >= 2) {
    const points = uniqAxis(
      withRel.map((r) => ({
        key: `${r.field_id}:${r.relative_day}:${r.label}`,
        xLabel: "",
        day: r.relative_day as number,
        rank: r.relative_day as number,
        label: eventTitle(r.label),
        date: r.date || r.anchor_date || null,
        phase: r.phase,
        highlight: r.highlight === true || isHighlightEvent(r.label),
        kind: r.kind,
      })),
    )
    return {
      points,
      mode: "relative",
      maxDay: Math.max(...points.map((p) => p.day ?? 0), 1),
    }
  }

  const withDate = records
    .filter((r) => r.date)
    .slice()
    .sort((a, b) => Date.parse(a.date!) - Date.parse(b.date!))
  if (withDate.length >= 2) {
    const t0 = Date.parse(withDate[0].date!)
    const points = uniqAxis(
      withDate.map((r) => {
        const day = Math.round((Date.parse(r.date!) - t0) / 86_400_000)
        return {
          key: `${r.field_id}:${r.date}:${r.label}`,
          xLabel: "",
          day,
          rank: day,
          label: eventTitle(r.label),
          date: r.date,
          phase: r.phase,
          highlight: r.highlight === true || isHighlightEvent(r.label),
          kind: r.kind,
        }
      }),
    )
    return {
      points,
      mode: "relative",
      maxDay: Math.max(...points.map((p) => p.day ?? 0), 1),
      note: `相对日由最早明确日期（${withDate[0].date}）推得，未另选时间基准`,
    }
  }

  const phases = [
    ...new Set(records.map((r) => r.phase).filter((p): p is string => !!p)),
  ].sort((a, b) => phaseRank(a) - phaseRank(b))

  if (!phases.length) {
    // Last resort: each dated/event record as an ordinal tick (no invented gaps).
    const events = records.filter((r) => r.kind === "event")
    const use = events.length ? events : records
    const points: AxisPoint[] = use.slice(0, 12).map((r, i) => ({
      key: `${r.field_id}:${i}`,
      xLabel: r.date || `第 ${i + 1} 个事件`,
      day: null,
      rank: i,
      label: eventTitle(r.label),
      date: r.date,
      phase: r.phase,
      highlight: r.highlight === true || isHighlightEvent(r.label),
    }))
    return {
      points,
      mode: "phase",
      maxDay: Math.max(points.length - 1, 1),
      note: points.length
        ? "缺少可对齐的相对日/多阶段，按事件序展示"
        : undefined,
    }
  }

  const points: AxisPoint[] = phases.map((phase, i) => {
    const sample =
      records.find((r) => r.phase === phase && r.kind === "event") ||
      records.find((r) => r.phase === phase)
    return {
      key: phase,
      xLabel: PHASE_LABEL[phase] || phase,
      day: null,
      rank: i,
      label: sample ? shortLabel(sample.label) : PHASE_LABEL[phase] || phase,
      phase,
      highlight: sample
        ? sample.highlight === true || isHighlightEvent(sample.label)
        : false,
    }
  })
  return {
    points,
    mode: "phase",
    maxDay: Math.max(points.length - 1, 1),
    note: "按业务阶段序展示，不虚构日期间隔",
  }
}

/** Full-bleed plot with comfortable label margins. */
const PLOT = { w: 1000, left: 36, right: 964 } as const

function xOf(rank: number, max: number, left = PLOT.left, right = PLOT.right) {
  if (max <= 0) return left
  return left + (rank / max) * (right - left)
}

function anchorFor(i: number, n: number): "start" | "middle" | "end" {
  if (n <= 1) return "middle"
  if (i === 0) return "start"
  if (i === n - 1) return "end"
  return "middle"
}

/** Same calendar day → one tick; keep clinical priority + count. */
function collapseAxisPoints(points: AxisPoint[]): AxisPoint[] {
  const groups = new Map<string, AxisPoint[]>()
  for (const p of points) {
    const key = p.date || `d:${p.day ?? p.rank}`
    const list = groups.get(key) || []
    list.push(p)
    groups.set(key, list)
  }
  const score = (x: AxisPoint) =>
    (x.highlight ? 4 : 0) +
    (/手术|入院|就诊|诊断|确诊|随访|死亡|末次/i.test(x.label) ? 3 : 0) +
    (/检验|检查|开立/i.test(x.label) ? 1 : 0)

  return [...groups.entries()]
    .map(([, group]) => {
      const sorted = [...group].sort((a, b) => score(b) - score(a))
      const main = sorted[0]
      if (group.length === 1) return main
      const labels = sorted.map((g) => g.label)
      const label =
        labels.length <= 2
          ? labels.join(" · ")
          : `${main.label} 等${labels.length}项`
      return {
        ...main,
        key: `day:${main.date || main.day}:${main.key}`,
        label: label.length > 22 ? label.slice(0, 21) + "…" : label,
        highlight: group.some((g) => g.highlight),
      }
    })
    .sort((a, b) => a.rank - b.rank)
}

/** Time-proportional X with a minimum gap so near-day clusters stay readable. */
function spreadXs(ranks: number[], maxRank: number, minGap = 88): number[] {
  const n = ranks.length
  if (!n) return []
  if (n === 1) return [(PLOT.left + PLOT.right) / 2]
  let xs = ranks.map((r) => xOf(r, Math.max(maxRank, 1)))
  for (let iter = 0; iter < 24; iter++) {
    for (let i = 1; i < n; i++) {
      const gap = xs[i] - xs[i - 1]
      if (gap < minGap) {
        const push = (minGap - gap) / 2
        xs[i - 1] -= push
        xs[i] += push
      }
    }
    if (xs[0] < PLOT.left) {
      const sh = PLOT.left - xs[0]
      xs = xs.map((x) => x + sh)
    }
    if (xs[n - 1] > PLOT.right) {
      const span = xs[n - 1] - xs[0] || 1
      const scale = (PLOT.right - PLOT.left) / span
      const origin = xs[0]
      xs = xs.map((x) => PLOT.left + (x - origin) * scale)
    }
  }
  return xs
}

function shortTimeLabel(xLabel: string) {
  const date = xLabel.match(/\d{4}-\d{2}-\d{2}/)
  if (date) return date[0]
  const d = xLabel.match(/\bD-?\d+\b/)
  if (d) return d[0]
  return xLabel.length > 16 ? xLabel.slice(0, 15) + "…" : xLabel
}

function pointDate(p: AxisPoint) {
  if (p.date) return shortTimeLabel(p.date)
  return shortTimeLabel(p.xLabel)
}

function EventTrack({
  points,
  maxDay,
  mode,
}: {
  points: AxisPoint[]
  maxDay: number
  mode: "relative" | "phase"
}) {
  const collapsed = collapseAxisPoints(points)
  const n = collapsed.length
  const ranks = collapsed.map((p) =>
    mode === "relative" ? (p.day ?? p.rank) : p.rank,
  )
  const xs = spreadXs(ranks, maxDay, n <= 6 ? 100 : 72)
  const h = 188
  const mid = 94
  const laneY = (i: number) => {
    const lane = i % 4
    if (lane === 0) return { title: mid - 36, sub: mid - 52 }
    if (lane === 1) return { title: mid + 40, sub: mid + 56 }
    if (lane === 2) return { title: mid - 58, sub: mid - 74 }
    return { title: mid + 62, sub: mid + 78 }
  }

  return (
    <svg
      viewBox={`0 0 ${PLOT.w} ${h}`}
      className="block w-full"
      style={{ aspectRatio: `${PLOT.w} / ${h}` }}
    >
      <line
        x1={PLOT.left}
        x2={PLOT.right}
        y1={mid}
        y2={mid}
        stroke="currentColor"
        strokeOpacity="0.28"
        strokeWidth="1.5"
      />
      {collapsed.map((p, i) => {
        const cx = xs[i]
        const fill = p.highlight ? "#e11d48" : "#818cf8"
        const anchor = anchorFor(i, n)
        const ly = laneY(i)
        const dateText = pointDate(p)
        return (
          <g key={p.key}>
            <line
              x1={cx}
              x2={cx}
              y1={Math.min(ly.title, mid) + 8}
              y2={Math.max(ly.title, mid) - 8}
              stroke={fill}
              strokeOpacity="0.35"
              strokeWidth="1"
            />
            <circle cx={cx} cy={mid} r={p.highlight ? 7 : 5.5} fill={fill} />
            <text
              x={cx}
              y={ly.title}
              fontSize="12"
              textAnchor={anchor}
              fill="currentColor"
            >
              {p.label}
            </text>
            <text
              x={cx}
              y={ly.sub}
              fontSize="10"
              textAnchor={anchor}
              fill="currentColor"
              opacity="0.55"
            >
              {dateText}
            </text>
          </g>
        )
      })}
    </svg>
  )
}

function StateTrack({
  points,
  maxDay,
  mode,
}: {
  points: AxisPoint[]
  maxDay: number
  mode: "relative" | "phase"
}) {
  const collapsed = collapseAxisPoints(points)
  if (collapsed.length < 2) {
    return (
      <p className="py-2 text-sm text-muted-foreground">
        阶段不足，无法绘制状态区间。
      </p>
    )
  }
  const ranks = collapsed.map((p) =>
    mode === "relative" ? (p.day ?? p.rank) : p.rank,
  )
  const xs = spreadXs(ranks, maxDay, 100)
  const gap = 6
  const h = 118
  const bands = collapsed.slice(0, -1).map((p, i) => {
    const next = collapsed[i + 1]
    const x1 = xs[i]
    const x2 = xs[i + 1]
    const phase = p.phase || null
    const colors = bandColors(phase, i)
    const width = Math.max(x2 - x1 - gap, 8)
    const startDate = pointDate(p)
    const endDate = pointDate(next)
    return {
      key: p.key,
      x1,
      x2,
      width,
      label: (phase && PHASE_LABEL[phase]) || p.label,
      range: startDate === endDate ? startDate : `${startDate}→${endDate}`,
      showLabel: width >= 40,
      showRange: width >= 72,
      ...colors,
    }
  })
  const ticks = collapsed.map((p, i) => ({
    x: xs[i],
    label: pointDate(p),
    anchor: anchorFor(i, collapsed.length),
  }))

  return (
    <svg
      viewBox={`0 0 ${PLOT.w} ${h}`}
      className="block w-full"
      style={{ aspectRatio: `${PLOT.w} / ${h}` }}
    >
      {bands.map((b) => (
        <g key={b.key}>
          <rect
            x={b.x1 + gap / 2}
            y={14}
            width={b.width}
            height={40}
            rx="6"
            fill={b.bg}
            stroke={b.stroke}
            strokeWidth="1"
          />
          {b.showLabel && (
            <text
              x={(b.x1 + b.x2) / 2}
              y={b.showRange ? 32 : 40}
              fontSize="12"
              textAnchor="middle"
              fill={b.fg}
            >
              {b.label}
            </text>
          )}
          {b.showRange && (
            <text
              x={(b.x1 + b.x2) / 2}
              y={46}
              fontSize="9"
              textAnchor="middle"
              fill={b.fg}
              opacity="0.85"
            >
              {b.range}
            </text>
          )}
        </g>
      ))}
      {ticks.map((t, i) => (
        <text
          key={`${t.label}-${i}`}
          x={t.x}
          y={88}
          fontSize="11"
          textAnchor={t.anchor}
          fill="currentColor"
          opacity="0.55"
        >
          {t.label}
        </text>
      ))}
    </svg>
  )
}

const SERIES_COLORS = ["#818cf8", "#34d399", "#fb7185", "#38bdf8", "#fbbf24"]

function axisCaption(axis: ObservationSeries["axis"]) {
  if (axis === "relative") return "时间 · 相对日"
  if (axis === "phase") return "时间 · 病程阶段"
  return "时间 · 观测次序"
}

function ObservationChart({
  series,
  compact = false,
  color = SERIES_COLORS[0],
}: {
  series: ObservationSeries
  compact?: boolean
  color?: string
}) {
  const w = PLOT.w
  const h = compact ? 180 : 240
  const pad = { l: 52, r: 20, t: 24, b: 72 }
  const xs = series.points.map((p) => p.x)
  const ys = series.points.map((p) => p.y)
  const minX = Math.min(...xs)
  const maxX = Math.max(...xs, minX + 1)
  const rawMin = Math.min(...ys)
  const rawMax = Math.max(...ys)
  const span = Math.max(rawMax - rawMin, Math.abs(rawMax) * 0.08, 1)
  const minY = rawMin - span * 0.12
  const maxY = rawMax + span * 0.12
  const X = (x: number) =>
    pad.l + ((x - minX) / (maxX - minX)) * (w - pad.l - pad.r)
  const Y = (y: number) =>
    pad.t + (1 - (y - minY) / (maxY - minY || 1)) * (h - pad.t - pad.b)
  const yTicks = [0, 0.5, 1].map((t) => minY + t * (maxY - minY))
  const path = series.points
    .map((p, i) => `${i ? "L" : "M"} ${X(p.x)} ${Y(p.y)}`)
    .join(" ")
  const n = series.points.length
  const labelEvery = n <= 8 ? 1 : Math.ceil(n / 8)
  const axisBase = h - pad.b

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-sm font-medium">
          <span
            className="mr-2 inline-block size-2.5 rounded-full"
            style={{ background: color }}
            aria-hidden
          />
          {series.label}
          <span className="ml-2 font-normal text-muted-foreground">
            {axisCaption(series.axis)} · {n} 个点
          </span>
        </p>
      </div>
      <svg
        viewBox={`0 0 ${w} ${h}`}
        className="block w-full"
        style={{ aspectRatio: `${w} / ${h}` }}
      >
        {yTicks.map((t) => (
          <g key={t}>
            <line
              x1={pad.l}
              x2={w - pad.r}
              y1={Y(t)}
              y2={Y(t)}
              stroke="currentColor"
              strokeOpacity="0.1"
              strokeDasharray="3 4"
            />
            <text
              x={pad.l - 8}
              y={Y(t) + 4}
              fontSize="11"
              textAnchor="end"
              fill="currentColor"
              opacity="0.45"
            >
              {t >= 1000 ? `${(t / 1000).toFixed(1)}K` : Math.round(t)}
            </text>
          </g>
        ))}
        <line
          x1={pad.l}
          x2={w - pad.r}
          y1={axisBase}
          y2={axisBase}
          stroke="currentColor"
          strokeOpacity="0.35"
          strokeWidth="1.25"
        />
        <path d={path} fill="none" stroke={color} strokeWidth="2.5" />
        {series.points.map((p, i) => {
          const show = i % labelEvery === 0 || i === n - 1
          const primary =
            p.date ||
            (p.day !== null && p.day !== undefined
              ? formatRelativeDay(p.day, p.date)
              : p.phase
                ? PHASE_LABEL[p.phase] || p.phase
                : "")
          const secondary = p.date
            ? [
                p.day !== null && p.day !== undefined
                  ? formatRelativeDay(p.day, p.date)
                  : "",
                p.phase ? PHASE_LABEL[p.phase] || p.phase : "",
              ]
                .filter(Boolean)
                .join(" · ")
            : p.date
              ? ""
              : p.phase && p.day !== null && p.day !== undefined
                ? PHASE_LABEL[p.phase] || p.phase
                : ""
          return (
            <g key={p.xLabel + p.y + i}>
              <line
                x1={X(p.x)}
                x2={X(p.x)}
                y1={axisBase}
                y2={axisBase + 4}
                stroke="currentColor"
                strokeOpacity="0.35"
              />
              <circle cx={X(p.x)} cy={Y(p.y)} r="4.5" fill={color} />
              <title>
                {series.label}: {p.y} @ {p.xLabel}
              </title>
              {(n <= 12 || show) && (
                <text
                  x={X(p.x)}
                  y={Y(p.y) - 10}
                  fontSize="10"
                  textAnchor="middle"
                  fill="currentColor"
                  opacity="0.75"
                >
                  {Math.round(p.y * 100) / 100}
                </text>
              )}
              {show && primary && (
                <>
                  <text
                    x={X(p.x)}
                    y={axisBase + 16}
                    fontSize="11"
                    fontWeight={600}
                    textAnchor={anchorFor(i, n)}
                    fill="currentColor"
                    opacity="0.85"
                  >
                    {primary}
                  </text>
                  {secondary && (
                    <text
                      x={X(p.x)}
                      y={axisBase + 30}
                      fontSize="10"
                      textAnchor={anchorFor(i, n)}
                      fill="currentColor"
                      opacity="0.5"
                    >
                      {secondary}
                    </text>
                  )}
                </>
              )}
            </g>
          )
        })}
        <text
          x={(pad.l + w - pad.r) / 2}
          y={h - 8}
          fontSize="11"
          textAnchor="middle"
          fill="currentColor"
          opacity="0.45"
        >
          时间
        </text>
      </svg>
    </div>
  )
}

function collapseTransitionPoints(points: AxisPoint[]): AxisPoint[] {
  // Same calendar day → keep the more clinical event once.
  const byDay = new Map<string, AxisPoint>()
  for (const p of points) {
    const key = p.date || String(p.day ?? p.rank)
    const prev = byDay.get(key)
    if (!prev) {
      byDay.set(key, p)
      continue
    }
    const score = (x: AxisPoint) =>
      (x.highlight ? 4 : 0) +
      (/手术|入院|诊断|确诊|随访|死亡|末次/i.test(x.label) ? 3 : 0) +
      (/出生/i.test(x.label) ? -1 : 0)
    if (score(p) > score(prev)) byDay.set(key, p)
  }
  return [...byDay.values()].sort((a, b) => a.rank - b.rank)
}

function StateTransition({ points }: { points: AxisPoint[] }) {
  const nodes = collapseTransitionPoints(points)
  if (!nodes.length) {
    return (
      <p className="text-sm text-muted-foreground">暂无状态转移节点。</p>
    )
  }
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        S₀、S₁… 表示病程步骤顺序；下方为事件名称与相对基准日的时间。
      </p>
      <div className="flex flex-wrap items-stretch gap-3 py-1">
        {nodes.map((p, i) => (
          <div key={p.key} className="flex items-center gap-3">
            <div
              className={
                "min-w-[8.5rem] max-w-[13rem] rounded-md border px-4 py-3 " +
                (p.highlight
                  ? "border-rose-500/50 bg-rose-500/10"
                  : "border-border/60 bg-muted/30")
              }
            >
              <div className="text-xs text-muted-foreground">
                第 {i + 1} 步 · S<sub>{i}</sub>
              </div>
              <div className="mt-1 text-sm font-medium leading-snug">
                {p.label}
              </div>
              <div className="mt-1 text-sm text-muted-foreground">{p.xLabel}</div>
              {p.phase && (
                <div className="mt-0.5 text-sm text-muted-foreground">
                  阶段：{PHASE_LABEL[p.phase] || p.phase}
                </div>
              )}
            </div>
            {i < nodes.length - 1 && (
              <span
                className="shrink-0 text-muted-foreground"
                aria-hidden
              >
                →
              </span>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}

type SeriesPoint = {
  x: number
  xLabel: string
  y: number
  day?: number | null
  date?: string | null
  phase?: string | null
}
type ObservationSeries = {
  label: string
  points: SeriesPoint[]
  axis: "relative" | "phase" | "order"
}

/** Only use dates/days that already exist on the record (from CSV via API). */
function recordDate(r: RecordRow): string | null {
  return r.date || r.anchor_date || null
}

function recordDay(r: RecordRow): number | null {
  return r.relative_day
}

/** 横轴时间标签：只展示记录自带的日期 / 相对日 / 阶段 */
function timeAxisLabel(opts: {
  day: number | null
  date?: string | null
  phase?: string | null
  fallback?: string
}) {
  const parts: string[] = []
  if (opts.date) parts.push(opts.date)
  if (opts.day !== null) parts.push(formatRelativeDay(opts.day, opts.date))
  if (opts.phase && PHASE_LABEL[opts.phase]) parts.push(PHASE_LABEL[opts.phase])
  else if (opts.phase) parts.push(opts.phase)
  if (!parts.length && opts.fallback) return opts.fallback
  return parts.join(" · ") || "—"
}

/**
 * Build series points strictly from API records (CSV-backed).
 * Do not invent calendar dates or interpolate values.
 */
function pointsForMetric(
  list: RecordRow[],
  _allRecords: RecordRow[],
): { points: SeriesPoint[]; axis: ObservationSeries["axis"] } {
  const raw = list
    .filter((r) => isNumeric(r.value))
    .map((r) => {
      const day = recordDay(r)
      const date = recordDate(r)
      return {
        y: asNumber(r.value),
        day,
        date,
        phase: r.phase,
        source_row: r.source_row ?? 0,
        field_id: r.field_id,
      }
    })

  raw.sort((a, b) => {
    if (a.day !== null && b.day !== null && a.day !== b.day) return a.day - b.day
    if (a.date && b.date && a.date !== b.date) return a.date.localeCompare(b.date)
    const pa = phaseRank(a.phase)
    const pb = phaseRank(b.phase)
    if (pa !== pb) return pa - pb
    return a.source_row - b.source_row || a.field_id.localeCompare(b.field_id)
  })

  // Drop exact duplicates (same field sample repeated).
  const seen = new Set<string>()
  const unique = raw.filter((p) => {
    const key = `${p.field_id}:${p.day}:${p.date}:${p.y}`
    if (seen.has(key)) return false
    seen.add(key)
    return true
  })

  const withTime = unique.filter((p) => p.day !== null || p.date)
  const use = withTime.length >= 2 ? withTime : unique

  const points: SeriesPoint[] = use.map((p, i) => {
    const x =
      p.day !== null
        ? p.day
        : p.date
          ? Date.parse(p.date)
          : i
    return {
      x,
      y: p.y,
      day: p.day,
      date: p.date,
      phase: p.phase,
      xLabel: timeAxisLabel({
        day: p.day,
        date: p.date,
        phase: p.phase,
        fallback: `第 ${i + 1} 次`,
      }),
    }
  })

  // Stable unique x for equal timestamps: keep all values but nudge only for
  // rendering order — actually keep same x (truthful); chart should handle it.
  // Prefer relative-day axis when available.
  const relCount = points.filter((p) => p.day !== null).length
  if (relCount >= 2) {
    return {
      points: points.map((p) => ({ ...p, x: p.day as number })),
      axis: "relative",
    }
  }
  const dateCount = points.filter((p) => p.date).length
  if (dateCount >= 2) {
    return {
      points: points.map((p) => ({
        ...p,
        x: p.date ? Date.parse(p.date!) : p.x,
      })),
      axis: "relative",
    }
  }
  if (points.some((p) => p.phase)) {
    return {
      points: points.map((p, i) => ({ ...p, x: i })),
      axis: "phase",
    }
  }
  return {
    points: points.map((p, i) => ({ ...p, x: i })),
    axis: "order",
  }
}

function collectObservationSeries(records: RecordRow[]): ObservationSeries[] {
  const candidates = new Map<string, RecordRow[]>()
  for (const r of records) {
    if (r.kind !== "observation" && r.kind !== "state") continue
    if (!isNumeric(r.value)) continue
    const key = metricKey(r.label)
    const list = candidates.get(key) || []
    list.push(r)
    candidates.set(key, list)
  }

  return [...candidates.entries()]
    .map(([label, list]) => {
      const { points, axis } = pointsForMetric(list, records)
      let score = points.length * 10 + list.length
      if (/afp|甲胎/i.test(label)) score += 8
      if (/alt|ast|肿瘤|指标|血小板|白细胞|血红蛋白/i.test(label)) score += 4
      return { label, points, axis, score }
    })
    .filter((s) => s.points.length >= 2)
    .sort((a, b) => b.score - a.score || b.points.length - a.points.length)
    .map(({ label, points, axis }) => ({ label, points, axis }))
}

function Panel({
  index,
  title,
  en,
  right,
  children,
}: {
  index: string
  title: string
  en: string
  right?: string
  children: ReactNode
}) {
  return (
    <section className="space-y-3 rounded-lg border bg-card/40 px-4 py-4">
      <div className="flex items-baseline justify-between gap-3">
        <h3 className="text-sm font-medium">
          {index} · {title}{" "}
          <span className="font-normal text-muted-foreground">{en}</span>
        </h3>
        {right && (
          <span className="text-sm tabular-nums text-muted-foreground">
            {right}
          </span>
        )}
      </div>
      {children}
    </section>
  )
}

/** Optional LLM / external multi-point series for panel 03. */
export type BoardObservationInput = {
  label: string
  unit?: string
  source?: string
  points: { date: string; value: number }[]
}

function observationInputsToSeries(
  inputs: BoardObservationInput[],
  origin: string | null,
): ObservationSeries[] {
  const t0 = origin ? Date.parse(origin) : NaN
  const hasOrigin = Number.isFinite(t0)
  return inputs
    .map((s) => {
      const labelBase = s.label.trim()
      const marked =
        s.source === "synthetic" && !/示意|synthetic/i.test(labelBase)
          ? `${labelBase}（示意）`
          : labelBase
      const pts = [...s.points]
        .filter((p) => Number.isFinite(p.value) && p.date)
        .map((p, i) => {
          const ts = Date.parse(p.date)
          const day = hasOrigin && Number.isFinite(ts)
            ? Math.round((ts - t0) / 86_400_000)
            : null
          return {
            x: day !== null ? day : i,
            y: p.value,
            xLabel: p.date,
            day,
            date: p.date,
          }
        })
        .sort((a, b) => a.x - b.x || a.date!.localeCompare(b.date!))
      return {
        label: marked,
        axis: (hasOrigin ? "relative" : "order") as ObservationSeries["axis"],
        points: pts,
      }
    })
    .filter((s) => s.points.length >= 2)
}

export type EntityTimelineBoardProps = {
  entityId: string
  origin?: string | null
  records: TimelineBoardRecord[]
  /** Hide panel 04 transition when not needed */
  showTransition?: boolean
  title?: string
  /** Extra observation series (e.g. LLM synthetic for viz). */
  observationSeries?: BoardObservationInput[]
}

export function EntityTimelineBoard({
  entityId,
  origin = null,
  records,
  showTransition = true,
  title = "Entity State Timeline",
  observationSeries = [],
}: EntityTimelineBoardProps) {
  const axis = useMemo(() => buildAxis(records), [records])
  const allSeries = useMemo(() => {
    const fromRecords = collectObservationSeries(records)
    const fromExtra = observationInputsToSeries(observationSeries, origin)
    // Prefer real multi-point first, then synthetic.
    return [...fromRecords, ...fromExtra]
  }, [records, observationSeries, origin])
  const [focusLabel, setFocusLabel] = useState("")
  const primary =
    allSeries.find((s) => s.label === focusLabel) || allSeries[0] || null
  const primaryIsSynthetic = Boolean(
    primary && /示意|synthetic/i.test(primary.label),
  )

  if (!records.length && !axis.points.length) return null

  const spanLabel =
    axis.mode === "relative"
      ? `${axis.maxDay} Days`
      : `${axis.points.length} Stages`

  return (
    <div className="space-y-4 rounded-lg border px-4 py-5 sm:px-5">
      <div className="min-w-0 space-y-1">
        <h2 className="text-lg font-semibold">
          {title}
          <span className="ml-2 text-sm font-normal text-muted-foreground">
            {entityId}
            {origin ? ` · T₀ ${origin}` : ""} · {spanLabel}
          </span>
        </h2>
        {axis.note && (
          <p className="text-sm text-muted-foreground">{axis.note}</p>
        )}
      </div>

      <div className="grid grid-cols-1 gap-4">
        <Panel index="01" title="事件时间轴" en="Event">
          {axis.points.length ? (
            <EventTrack
              points={axis.points}
              maxDay={axis.maxDay}
              mode={axis.mode}
            />
          ) : (
            <p className="text-sm text-muted-foreground">暂无事件点。</p>
          )}
        </Panel>

        <Panel index="02" title="状态时间轴" en="State">
          <StateTrack
            points={axis.points}
            maxDay={axis.maxDay}
            mode={axis.mode}
          />
        </Panel>

        <Panel
          index="03"
          title="观测序列"
          en="Observation"
          right={
            primary ? `${primary.label} · ${primary.points.length} 点` : undefined
          }
        >
          {allSeries.length > 1 && (
            <div className="mb-3 flex flex-wrap gap-2">
              {allSeries.map((s, i) => (
                <button
                  key={s.label}
                  type="button"
                  className={
                    "rounded-md border px-3 py-1.5 text-sm " +
                    (s.label === primary?.label
                      ? "bg-foreground text-background"
                      : "hover:bg-muted/50")
                  }
                  onClick={() => setFocusLabel(s.label)}
                >
                  <span
                    className="mr-1.5 inline-block size-2 rounded-full"
                    style={{
                      background: SERIES_COLORS[i % SERIES_COLORS.length],
                    }}
                    aria-hidden
                  />
                  {s.label}
                  <span className="ml-1.5 text-xs opacity-70">
                    {s.points.length}
                  </span>
                </button>
              ))}
            </div>
          )}
          {primaryIsSynthetic && (
            <p className="mb-2 text-xs text-muted-foreground">
              以下曲线为模型生成的示意序列，仅供可视化预览，非原始检验明细。
            </p>
          )}
          {primary ? (
            <ObservationChart
              series={primary}
              color={
                SERIES_COLORS[
                  Math.max(
                    0,
                    allSeries.findIndex((s) => s.label === primary.label),
                  ) % SERIES_COLORS.length
                ]
              }
            />
          ) : (
            <p className="text-sm text-muted-foreground">
              无同一指标多时点数值；点击「AI 解读」可由模型生成示意曲线。
            </p>
          )}
        </Panel>

        {showTransition && (
          <Panel index="04" title="状态转移" en="Transition">
            <StateTransition points={axis.points} />
          </Panel>
        )}
      </div>
    </div>
  )
}

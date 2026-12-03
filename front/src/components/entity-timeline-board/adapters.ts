import type { TimelineBoardRecord } from "./EntityTimelineBoard"

/** Minimal course-process event shape (local CSV preview). */
export type CourseBoardEvent = {
  kind: string
  date: string
  title: string
  detail?: string
  datetime_raw?: string
  date_column?: string
}

const KIND_PHASE: Record<string, string> = {
  visit: "baseline",
  diagnosis: "preoperative",
  order: "preoperative",
  lab: "treatment",
  exam: "treatment",
  pathology: "postoperative",
  surgery: "treatment",
  followup: "followup",
  death: "followup",
}

const KIND_LABEL: Record<string, string> = {
  visit: "就诊",
  diagnosis: "诊断",
  order: "开立",
  lab: "检验",
  exam: "检查",
  pathology: "病理",
  surgery: "手术",
  followup: "随访",
  death: "死亡",
}

function parseLabValue(title: string, detail?: string): number | null {
  const fromTitle = title.match(/=\s*([-+]?\d+(\.\d+)?)/)
  if (fromTitle) return Number(fromTitle[1])
  const fromDetail = (detail || "").match(/^([-+]?\d+(\.\d+)?)/)
  if (fromDetail) return Number(fromDetail[1])
  return null
}

function labMetricLabel(title: string): string {
  const before = title.split("=")[0]?.trim()
  if (before) {
    return before.replace(/\(.*?\)/g, "").trim() || before
  }
  return title
}

/**
 * Map wide-row course events → board records.
 * Clinical milestones → kind=event; numeric labs → observation (+ event marker).
 * `highlightIds` are AI brief ids like e0 / e3 (index into events).
 */
export function courseEventsToBoardRecords(
  events: CourseBoardEvent[],
  highlightIds: string[] = [],
): TimelineBoardRecord[] {
  const hi = new Set(highlightIds)
  const out: TimelineBoardRecord[] = []
  events.forEach((e, i) => {
    const phase = KIND_PHASE[e.kind] || null
    const kindZh = KIND_LABEL[e.kind] || e.kind
    const isLab = e.kind === "lab"
    const numeric = isLab ? parseLabValue(e.title, e.detail) : null
    const eventId = `e${i}`
    const highlight = hi.has(eventId) || hi.has(String(i))

    if (isLab && numeric !== null) {
      out.push({
        field_id: `obs:${e.kind}:${e.date}:${i}`,
        label: labMetricLabel(e.title),
        kind: "observation",
        value: numeric,
        date: e.date,
        anchor_date: e.date,
        relative_day: null,
        phase,
        source_row: i,
        highlight,
      })
    }

    out.push({
      field_id: `evt:${e.kind}:${e.date}:${i}`,
      label: isLab ? e.title : `${kindZh}·${e.title}`,
      kind: "event",
      value: e.detail || e.title,
      date: e.date,
      anchor_date: e.date,
      relative_day: null,
      phase,
      source_row: i,
      highlight,
    })
  })
  return out
}

export function boardOriginFromEvents(events: CourseBoardEvent[]): string | null {
  if (!events.length) return null
  const sorted = [...events].sort((a, b) => a.date.localeCompare(b.date))
  return sorted[0]?.date ?? null
}

/** Client-side wide-row course projection (baseline CSV). Dates from cells only. */

export type CourseEvent = {
  kind: string
  date: string
  datetime_raw: string
  title: string
  detail: string
  date_column: string
}

export type CourseState = {
  state: string
  label: string
  start: string
  end: string | null
}

export type CourseResult = {
  entity_id: string
  attributes: { label: string; value: string }[]
  events: CourseEvent[]
  states: CourseState[]
  summary: {
    event_count: number
    state_count: number
    span_days: number | null
  }
  hint: string
}

const NA = new Set(["", "na", "n/a", "null", "none", "nan", "-", "—"])

const SPECS: {
  kind: string
  dates: string[]
  titles: string[]
  details: string[]
}[] = [
  {
    kind: "visit",
    dates: ["就诊/入院日期", "入院时间", "visit_date", "admission_time"],
    titles: ["就诊类型", "主诊断", "visit_type", "main_diagnosis"],
    details: ["主诊断ICD10名称", "西医门急诊诊断", "icd10_name", "out_diagnosis_name"],
  },
  {
    kind: "diagnosis",
    dates: ["诊断日期", "diagnosis_date"],
    titles: ["诊断名称", "诊断类型", "disease_name", "diagnosis_type_name"],
    details: ["诊断ICD10名称", "icd10_name"],
  },
  {
    kind: "order",
    dates: ["开立时间", "prescribed_time"],
    titles: ["检验套餐名称", "item_chinese_name"],
    details: [],
  },
  {
    kind: "lab",
    dates: ["检验日期", "test_time"],
    titles: ["检验项目名称(归一)", "检验项目名称", "item_name"],
    details: ["检验定量结果", "检验定量结果单位", "test_result", "unit", "hybrid_result"],
  },
  {
    kind: "exam",
    dates: ["检查日期", "exam_date"],
    titles: ["检查名称(归一)", "检查名称", "exam_name"],
    details: ["检查结论", "exam_conclusion", "检查类型", "exam_type"],
  },
  {
    kind: "surgery",
    dates: ["手术开始时间", "surgery_start_datetime"],
    titles: ["手术名称", "surgical_name"],
    details: ["术后诊断", "术前诊断", "post_operative_diagnosis", "pre_operative_diagnosis"],
  },
  {
    kind: "followup",
    dates: ["死亡或末次就诊随访时间", "death_or_last_visit_date"],
    titles: ["末次就诊类型", "last_visit_type"],
    details: ["末次(门诊/出院)诊断", "末次就诊现病史", "last_diagnosis"],
  },
  {
    kind: "death",
    dates: ["死亡时间", "death_time"],
    titles: ["死亡原因", "death_reason"],
    details: [],
  },
]

function present(v: string | undefined | null) {
  const t = (v ?? "").trim()
  return Boolean(t) && !NA.has(t.toLowerCase())
}

function isCjk(s: string) {
  return /[\u4e00-\u9fff]/.test(s)
}

/** Minimal CSV parser (quoted fields, commas). */
export function parseCsv(text: string): string[][] {
  const rows: string[][] = []
  let row: string[] = []
  let cell = ""
  let i = 0
  let inQuotes = false
  const src = text.replace(/^\uFEFF/, "")
  while (i < src.length) {
    const ch = src[i]
    if (inQuotes) {
      if (ch === '"') {
        if (src[i + 1] === '"') {
          cell += '"'
          i += 2
          continue
        }
        inQuotes = false
        i += 1
        continue
      }
      cell += ch
      i += 1
      continue
    }
    if (ch === '"') {
      inQuotes = true
      i += 1
      continue
    }
    if (ch === ",") {
      row.push(cell)
      cell = ""
      i += 1
      continue
    }
    if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && src[i + 1] === "\n") i += 1
      row.push(cell)
      rows.push(row)
      row = []
      cell = ""
      i += 1
      continue
    }
    cell += ch
    i += 1
  }
  if (cell.length || row.length) {
    row.push(cell)
    rows.push(row)
  }
  return rows.filter((r) => r.some((c) => c.trim()))
}

function nonemptyRatio(row: string[]) {
  if (!row.length) return 0
  return row.filter((c) => c.trim()).length / row.length
}

function identifierRatio(row: string[]) {
  const cells = row.filter((c) => c.trim())
  if (!cells.length) return 0
  const ident = cells.filter((c) => /^[A-Za-z_][A-Za-z0-9_]*$/.test(c.trim())).length
  return ident / cells.length
}

/** Prefer Chinese business header when baseline has zh + en rows. */
export function splitHeaderAndRows(rows: string[][]): {
  names: string[]
  aliases: string[][]
  data: string[][]
} {
  let index = 0
  while (index < rows.length && nonemptyRatio(rows[index]) < 0.5) index += 1
  if (index >= rows.length) throw new Error("找不到表头")

  const headers: string[][] = [rows[index]]
  index += 1
  while (index < rows.length && headers.length < 3) {
    const cand = rows[index]
    if (nonemptyRatio(cand) < 0.5) break
    if (identifierRatio(cand) < 0.6) break
    headers.push(cand)
    index += 1
  }

  // Prefer the header with more CJK (business names); else densest.
  const scored = headers.map((h, hi) => ({
    hi,
    cjk: h.filter((c) => isCjk(c)).length,
    filled: h.filter((c) => c.trim()).length,
  }))
  scored.sort((a, b) => b.cjk - a.cjk || b.filled - a.filled)
  const primary = headers[scored[0].hi]
  const width = primary.length
  const aliases: string[][] = Array.from({ length: width }, (_, i) => {
    const names = headers.map((h) => (h[i] || "").trim()).filter(Boolean)
    return [...new Set(names)]
  })
  const names = aliases.map((a, i) => a[0] || `col_${i + 1}`)
  return { names, aliases, data: rows.slice(index) }
}

function normalizeDate(raw: string): string | null {
  const text = raw.trim()
  if (!text) return null
  const m1 = text.match(/^(\d{4})[-/](\d{1,2})[-/](\d{1,2})/)
  if (m1) {
    const y = m1[1]
    const mo = m1[2].padStart(2, "0")
    const d = m1[3].padStart(2, "0")
    return `${y}-${mo}-${d}`
  }
  const m2 = text.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})/)
  if (m2) {
    const mo = m2[1].padStart(2, "0")
    const d = m2[2].padStart(2, "0")
    const y = m2[3]
    return `${y}-${mo}-${d}`
  }
  return null
}

function matchCols(aliases: string[][], names: string[], needles: string[]) {
  const hits: { index: number; label: string }[] = []
  for (let i = 0; i < aliases.length; i++) {
    const labels = aliases[i]
    for (const needle of needles) {
      const hit = labels.find(
        (lab) =>
          lab === needle ||
          lab.startsWith(needle + "_") ||
          (isCjk(needle) && lab.includes(needle)),
      )
      if (hit) {
        hits.push({ index: i, label: names[i] })
        break
      }
    }
  }
  return hits
}

function cellAt(row: string[], aliases: string[][], ...needles: string[]) {
  for (const needle of needles) {
    for (let i = 0; i < aliases.length; i++) {
      if (aliases[i].some((lab) => lab === needle) && present(row[i])) {
        return row[i].trim()
      }
    }
  }
  for (const needle of needles) {
    for (let i = 0; i < aliases.length; i++) {
      if (
        aliases[i].some(
          (lab) => lab.includes(needle) || lab.startsWith(needle + "_"),
        ) &&
        present(row[i])
      ) {
        return row[i].trim()
      }
    }
  }
  return ""
}

export function preferEntityColumn(aliases: string[][], names: string[]) {
  let best = { score: -1, index: 0 }
  for (let i = 0; i < aliases.length; i++) {
    let score = 0
    for (const lab of aliases[i]) {
      const low = lab.toLowerCase()
      if (lab === "patient_sn" || lab === "患者标识" || low.includes("patient_sn"))
        score += 30
      if (lab.includes("患者") && (lab.includes("标识") || low.includes("id")))
        score += 20
      if (low.endsWith("_sn") || low === "patient_id") score += 12
    }
    if (score > best.score) best = { score, index: i }
  }
  return best.score > 0 ? { index: best.index, name: names[best.index] } : { index: 0, name: names[0] }
}

export function listEntityIds(
  data: string[][],
  entityIndex: number,
  search = "",
  limit = 50,
) {
  const q = search.trim().toLowerCase()
  const keys = [
    ...new Set(
      data
        .map((r) => (r[entityIndex] || "").trim())
        .filter((v) => present(v) && (!q || v.toLowerCase().includes(q))),
    ),
  ].sort()
  return { items: keys.slice(0, limit), total: keys.length }
}

export function projectRow(
  row: string[],
  names: string[],
  aliases: string[][],
  entityId: string,
): CourseResult {
  const events: CourseEvent[] = []
  const used = new Set<string>()

  for (const spec of SPECS) {
    const dateCols = matchCols(aliases, names, spec.dates)
    dateCols.forEach((dc, slot) => {
      const raw = (row[dc.index] || "").trim()
      if (!present(raw)) return
      const day = normalizeDate(raw)
      if (!day) return

      let title = ""
      let details: string[] = []
      if (spec.kind === "exam" && slot >= 1) {
        title =
          cellAt(row, aliases, "exam_name_2", "检查名称", "imaging_conclusion", "病理结论") ||
          spec.kind
        details = [
          cellAt(row, aliases, "imaging_conclusion", "病理结论"),
          cellAt(row, aliases, "imaging_finding", "病理所见"),
        ].filter(Boolean)
      } else {
        title = cellAt(row, aliases, ...spec.titles) || spec.kind
        details = spec.details
          .map((d) => cellAt(row, aliases, d))
          .filter(Boolean)
      }

      if (spec.kind === "lab") {
        const value = cellAt(
          row,
          aliases,
          "检验定量结果",
          "检验定性定量结果",
          "test_result",
          "hybrid_result",
        )
        const unit = cellAt(row, aliases, "检验定量结果单位", "unit")
        const item = cellAt(
          row,
          aliases,
          "检验项目名称(归一)",
          "检验项目名称",
          "item_name",
        )
        if (value) title = `${item || "检验"} = ${value}${unit ? ` ${unit}` : ""}`
      }

      const key = `${spec.kind}|${day}|${title.slice(0, 80)}`
      if (used.has(key)) return
      used.add(key)

      let kind = spec.kind
      if (
        spec.kind === "exam" &&
        /活检|病理|patholog|biopsy/i.test(title)
      ) {
        kind = "pathology"
      }

      events.push({
        kind,
        date: day,
        datetime_raw: raw,
        title: title.slice(0, 160),
        detail: details.join(" · ").slice(0, 400),
        date_column: dc.label,
      })
    })
  }

  events.sort((a, b) => a.date.localeCompare(b.date) || a.kind.localeCompare(b.kind))

  const byKind: Record<string, string> = {}
  for (const e of events) byKind[e.kind] = e.date
  const milestones: { start: string; state: string; label: string }[] = []
  if (byKind.visit || byKind.diagnosis) {
    milestones.push({
      start: byKind.visit || byKind.diagnosis,
      state: "admitted",
      label: "入院/就诊",
    })
  }
  if (byKind.surgery) {
    milestones.push({ start: byKind.surgery, state: "operated", label: "已手术" })
  }
  if (byKind.followup && byKind.followup !== byKind.death) {
    milestones.push({ start: byKind.followup, state: "followup", label: "随访" })
  }
  if (byKind.death) {
    milestones.push({ start: byKind.death, state: "deceased", label: "死亡" })
  }
  milestones.sort((a, b) => a.start.localeCompare(b.start))
  const states: CourseState[] = milestones.map((m, i) => ({
    state: m.state,
    label: m.label,
    start: m.start,
    end: milestones[i + 1]?.start ?? null,
  }))

  const attrs: { label: string; value: string }[] = []
  for (const lab of [
    "本人姓名",
    "name",
    "基线_性别",
    "性别",
    "gender",
    "主诊断",
    "main_diagnosis",
  ]) {
    const v = cellAt(row, aliases, lab)
    if (v && !attrs.some((a) => a.value === v && a.label === lab)) {
      attrs.push({ label: lab, value: v })
    }
  }

  let span: number | null = null
  if (events.length >= 2) {
    const a = Date.parse(events[0].date)
    const b = Date.parse(events[events.length - 1].date)
    span = Math.round((b - a) / 86400000)
  }

  return {
    entity_id: entityId,
    attributes: attrs,
    events,
    states,
    summary: {
      event_count: events.length,
      state_count: states.length,
      span_days: span,
    },
    hint: events.length
      ? "已从本机 CSV 同行日期列生成。"
      : "该行未找到可解析的日期事件列。",
  }
}

export function findEntityRow(
  data: string[][],
  entityIndex: number,
  entityId: string,
) {
  const needle = entityId.trim()
  return data.findIndex((r) => (r[entityIndex] || "").trim() === needle)
}

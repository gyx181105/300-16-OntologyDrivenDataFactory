import type { ProductionProgress } from "@/hooks/use-production-progress"

export type StepTone = "todo" | "current" | "done"

export type JourneyStep = {
  path: string
  title: string
  hint: string
}

export const productionSteps: JourneyStep[] = [
  { path: "/datasets", title: "导入数据", hint: "上传 CSV 或选择已有数据集" },
  { path: "/profiling", title: "数据画像", hint: "检查字段类型、缺失值与分布" },
  {
    path: "/cognitive-v2",
    title: "识别与审核",
    hint: "整表生成本体草案，审核字段映射与规则",
  },
  {
    path: "/gir-v2",
    title: "治理生产",
    hint: "规则包驱动治理计划并执行",
  },
  { path: "/exports", title: "数据资产", hint: "登记治理产物，下载并回看来源" },
  {
    path: "/learning-factory",
    title: "持续学习",
    hint: "重新构建样本，检查知识回流并导出",
  },
]

export const JOB_STATUS_LABEL: Record<string, string> = {
  review_required: "待审批",
  approved: "已审批",
  running: "执行中",
  validated: "已完成",
  failed: "失败",
}

/** 六步完成态：done / current / todo（学习步不标假完成） */
export function stepTones(
  steps: JourneyStep[],
  p: ProductionProgress | undefined,
  hasDataset: boolean,
): StepTone[] {
  const reviewed = p ? Object.keys(p.reviewed).length : 0
  const job = p?.latest_job
  const flags = [
    hasDataset,
    (p?.total_fields ?? 0) > 0,
    reviewed > 0 || (p?.mapped ?? 0) > 0,
    Boolean(job),
    Boolean(p?.latest_job_registered || (p?.asset_count ?? 0) > 0),
    false,
  ]
  const firstOpen = flags.findIndex((ok) => !ok)
  return steps.map((_, i) => {
    if (flags[i]) return "done"
    if (firstOpen === i) return "current"
    return "todo"
  })
}

export function journeyNext(
  p: ProductionProgress,
): { path: string; title: string; state?: { jobId: string } } {
  const job = p.latest_job
  if (p.next_offset !== null) {
    return { path: "/cognitive-v2", title: "继续审核未处理字段" }
  }
  if (job?.status === "validated") {
    if (p.latest_job_registered) {
      return { path: "/learning-factory", title: "查看训练样本与知识回流" }
    }
    return {
      path: "/exports",
      title: "注册治理产物",
      state: { jobId: job.id },
    }
  }
  if (job?.status === "approved") {
    return { path: "/gir-v2", title: "继续执行治理" }
  }
  if (job?.status === "review_required") {
    return { path: "/gir-v2", title: "继续审批治理计划" }
  }
  if (job?.status === "running") {
    return { path: "/gir-v2", title: "查看执行状态" }
  }
  return { path: "/gir-v2", title: "配置治理策略" }
}

export function journeyGap(p: ProductionProgress): string {
  const reviewed = Object.keys(p.reviewed).length
  const job = p.latest_job
  if (p.total_fields === 0) return "尚未完成数据画像，请先查看字段画像。"
  if (p.next_offset !== null) {
    return `还有未审核字段（已审 ${reviewed}/${p.total_fields}），建议继续识别与审核。`
  }
  if (!job) return "字段审核已推进，可以进入治理生产。"
  if (job.status === "failed") return "最近治理任务失败，请回到治理生产重试或调整规则。"
  if (job.status === "validated" && !p.latest_job_registered) {
    return "治理已完成，可将产物注册为数据资产。"
  }
  if (job.status === "validated" && p.latest_job_registered) {
    return "资产已注册，可进入持续学习查看样本与知识回流。"
  }
  return `最近治理任务：${JOB_STATUS_LABEL[job.status] ?? job.status}。`
}

export function linkStateForStep(
  path: string,
  p: ProductionProgress | undefined,
): { jobId: string } | undefined {
  const jobId = p?.latest_job?.id
  if (!jobId || p?.latest_job?.status !== "validated") return undefined
  if (path === "/exports" || path === "/quality" || path === "/lineage" || path === "/gir-v2") {
    return { jobId }
  }
  return undefined
}

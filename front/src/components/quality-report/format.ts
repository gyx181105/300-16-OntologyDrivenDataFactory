import type { QualityTaskStatus } from "./types";

export function formatDuration(ms: number | null | undefined): string {
  if (ms == null || Number.isNaN(ms)) return "—";
  const n = Math.max(0, Math.round(ms));
  if (n < 1000) return `${n} ms`;
  if (n < 10_000) return `${(n / 1000).toFixed(2)} s`;
  if (n < 60_000) return `${(n / 1000).toFixed(1)} s`;
  const sec = Math.round(n / 1000);
  const m = Math.floor(sec / 60);
  const s = sec % 60;
  return `${m}:${String(s).padStart(2, "0")}`;
}

export function formatScore(n: number) {
  return Number.isInteger(n) ? String(n) : n.toFixed(1);
}

export function formatIso(iso: string) {
  try {
    const d = new Date(iso);
    return `${d.getMonth() + 1}/${d.getDate()} ${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  } catch {
    return iso;
  }
}

export function shortTestType(t: string) {
  if (t.includes("not_null")) return "not_null";
  if (t.includes("unique")) return "unique";
  if (t.includes("accepted")) return "accepted_values";
  if (t.includes("relationship")) return "relationships";
  return t.slice(0, 24) || "—";
}

export function statusLabel(s: QualityTaskStatus) {
  if (s === "succeeded") return "成功";
  if (s === "failed") return "失败";
  if (s === "running") return "进行中";
  return "未执行";
}

import type { JobRecord } from "./generated/models/JobRecord";

export function jobDate(value: string | null): string {
  const date = value ? new Date(value) : null;
  return date && Number.isFinite(date.getTime()) ? date.toLocaleString("de-DE", { timeZone: "Europe/Berlin" }) : "Nicht überliefert";
}

export function jobDuration(start: string | null, end: string | null = null): string {
  if (!start) return "Dauer nicht überliefert";
  const elapsed = (end ? new Date(end).getTime() : Date.now()) - new Date(start).getTime();
  if (!Number.isFinite(elapsed)) return "Dauer nicht überliefert";
  const seconds = Math.max(0, Math.floor(elapsed / 1000));
  if (seconds < 60) return `${seconds} Sekunden`;
  if (seconds < 3600) return `${Math.floor(seconds / 60)} Minuten`;
  return `${Math.floor(seconds / 3600)} Stunden ${Math.floor((seconds % 3600) / 60)} Minuten`;
}

export function jobTiming(job: JobRecord): string {
  if (job.status === "RUNNING") return `Läuft seit ${jobDate(job.at)} · ${jobDuration(job.at)}`;
  if (job.status === "PENDING") return `Eingereiht seit ${jobDate(job.at)} · ${jobDuration(job.at)}`;
  return `Beendet: ${jobDate(job.at)}`;
}

export function jobBadge(job: JobRecord): HTMLElement {
  const badge = document.createElement("strong");
  badge.className = `job-status job-status-${job.status.toLowerCase()}`;
  const symbol =
    job.status === "DONE" ? "✓" : job.status === "COMPLETED" ? "•" : job.status === "FAILED" ? "!" : job.status === "CANCELLED" ? "×" : "◷";
  badge.textContent = `${symbol} ${job.status_label}`;
  return badge;
}

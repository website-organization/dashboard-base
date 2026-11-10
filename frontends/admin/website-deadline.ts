export function websiteDeadline(value: string | null, unit: "hours" | "days", now = Date.now()): string {
  if (!value) return "Keine Frist hinterlegt";
  const until = new Date(value).getTime();
  if (!Number.isFinite(until)) return "Zeitpunkt nicht verfügbar";
  const remaining = Math.max(0, Math.ceil((until - now) / (unit === "hours" ? 3600000 : 86400000)));
  return unit === "hours" ? `${remaining} Std.` : `${remaining} Tage`;
}

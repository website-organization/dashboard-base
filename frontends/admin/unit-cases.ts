import type { AdminTestCheck } from "./generated/models/AdminTestCheck";

export function unitCases(check: AdminTestCheck): HTMLDetailsElement | null {
  if (!check.cases?.length) return null;
  const details = document.createElement("details");
  details.className = "unit-cases";
  details.dataset.testCases = check.id;
  details.open = check.status === "FAILED";
  const title = document.createElement("summary");
  const passed = check.cases.filter((entry) => entry.status === "PASSED").length;
  const skipped = check.cases.filter((entry) => entry.status === "SKIPPED").length;
  title.textContent = `${passed} von ${check.cases.length} Eingabefällen bestanden${skipped ? ` · ${skipped} übersprungen` : ""}`;
  const list = document.createElement("ol");
  for (const entry of check.cases) {
    const item = document.createElement("li");
    const status = entry.status === "PASSED" ? "Bestanden" : entry.status === "SKIPPED" ? "Übersprungen" : "Fehlgeschlagen";
    item.textContent = `${status} · ${entry.name} · ${entry.duration_ms} ms`;
    item.className = entry.status === "PASSED" ? "health-passed" : "health-failed";
    if (entry.message) {
      const message = document.createElement("pre");
      message.textContent = entry.message;
      item.append(message);
    }
    list.append(item);
  }
  details.append(title, list);
  return details;
}

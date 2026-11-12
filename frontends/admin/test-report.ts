import type { AdminTestRun } from "./generated/models/AdminTestRun";
import { unitCases } from "./unit-cases";

const labels: Record<string, string> = {
  PENDING: "Eingeplant",
  QUEUED: "Eingeplant",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Fehlgeschlagen",
  CANCELLING: "Wird beendet und bereinigt",
  CANCELLED: "Abgebrochen",
  SKIPPED: "Nicht ausgeführt",
};

export function testStatus(status: string): string {
  return labels[status] ?? status;
}

export function activeTest(run: AdminTestRun): boolean {
  return ["PENDING", "QUEUED", "RUNNING", "CANCELLING"].includes(run.status);
}

export function testReport(run: AdminTestRun, expanded: boolean, cancel: () => void): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.testRun = String(run.id);
  details.open = expanded;
  const summary = document.createElement("summary");
  summary.textContent = `${new Date(run.requested_at).toLocaleString("de-DE")} · ${testStatus(run.status)}`;
  const completed = run.checks.filter((check) => check.status === "PASSED" || check.status === "FAILED").length;
  const progress = document.createElement("progress");
  progress.max = run.total;
  progress.value = completed;
  progress.setAttribute("aria-label", `Testfortschritt: ${completed} von ${run.total}`);
  const text = document.createElement("p");
  text.textContent = `${completed} von ${run.total} Prüfungen abgeschlossen`;
  details.append(summary, text, progress);
  const groups = document.createElement("ul");
  for (const group of run.groups ?? []) {
    const item = document.createElement("li");
    item.textContent = `${group.name}: ${testStatus(group.status)} · ${group.completed}/${group.total} · ${group.duration_ms} ms`;
    groups.append(item);
  }
  details.append(groups);
  const list = document.createElement("ul");
  for (const check of run.checks) {
    const item = document.createElement("li");
    item.className = check.status === "PASSED" ? "health-passed" : check.status === "FAILED" ? "health-failed" : "";
    item.textContent = `${testStatus(check.status)} · ${check.name}${check.duration_ms === null ? "" : ` · ${check.duration_ms} ms`}`;
    if (check.message) {
      const message = document.createElement("pre");
      message.textContent = check.message;
      item.append(message);
    }
    const cases = unitCases(check);
    if (cases) item.append(cases);
    list.append(item);
  }
  details.append(list);
  const evidence = document.createElement("div");
  evidence.className = "mock-evidence";
  for (const screenshot of run.screenshots) {
    const link = document.createElement("a");
    link.href = screenshot.url;
    link.textContent = screenshot.label;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    evidence.append(link);
  }
  details.append(evidence);
  if (run.error) {
    const error = document.createElement("p");
    error.textContent = `Auftrag konnte nicht abgeschlossen werden: ${run.error}`;
    details.append(error);
  }
  if (run.completed_at) {
    const ended = document.createElement("p");
    ended.textContent = `Beendet: ${new Date(run.completed_at).toLocaleString("de-DE")}`;
    details.append(ended);
  }
  const download = document.createElement("button");
  download.type = "button";
  download.className = "secondary";
  download.textContent = "Bericht herunterladen";
  download.addEventListener("click", () => {
    const url = URL.createObjectURL(new Blob([JSON.stringify(run, null, 2)], { type: "application/json" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = `testbericht-${run.id}.json`;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
  details.append(download);
  if (activeTest(run)) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.textContent = "Test abbrechen";
    button.disabled = run.status === "CANCELLING";
    button.addEventListener("click", cancel);
    details.append(button);
  }
  return details;
}

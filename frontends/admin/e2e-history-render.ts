import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import { testStatus } from "./test-report";

export function e2eName(scenario: string): string {
  const names: Record<string, string> = {
    "website-flow": "Website-Gesamttest",
    "website-preview-flow": "Vorschau erstellen und annehmen",
    "website-update-flow": "Portal-Änderung erstellen und annehmen",
    "lead-flow": "Freelancer → Admin",
  };
  return names[scenario] ?? scenario;
}

export function e2eStatus(status: E2ERunSummary["status"]): string {
  const symbol = status === "PASSED" ? "✓" : status === "FAILED" ? "✕" : ["CANCELLED", "QUEUED"].includes(status) ? "○" : "◷";
  return `${symbol} ${status === "RESETTING" ? "Wird bereinigt" : testStatus(status)}`;
}

export function e2eSummary(run: E2ERunSummary, open: (run: E2ERunSummary) => void): HTMLTableRowElement {
  const row = document.createElement("tr");
  row.dataset.e2eRun = run.id;
  const label = document.createElement("button");
  label.type = "button";
  label.className = "secondary";
  label.id = `e2e-details-${run.id}`;
  label.textContent = e2eName(run.scenario);
  label.addEventListener("click", () => open(run));
  const status = document.createElement("span");
  status.className = `e2e-status e2e-status-${run.status.toLowerCase()}`;
  status.textContent = e2eStatus(run.status);
  const values = [
    ["Test", label],
    ["Ergebnis", status],
    ["Angefordert", new Date(run.requested_at).toLocaleString("de-DE")],
    ["Beendet", run.completed_at ? new Date(run.completed_at).toLocaleString("de-DE") : "Noch nicht beendet"],
  ] as const;
  for (const [name, value] of values) {
    const cell = document.createElement("td");
    cell.dataset.label = name;
    if (typeof value === "string") cell.textContent = value;
    else cell.append(value);
    row.append(cell);
  }
  return row;
}

export function e2eTable(runs: E2ERunSummary[], open: (run: E2ERunSummary) => void): HTMLElement {
  if (!runs.length) {
    const empty = document.createElement("p");
    empty.textContent = "Keine E2E-Läufe für diese Filter vorhanden.";
    return empty;
  }
  const table = document.createElement("table");
  table.className = "e2e-history-table";
  const caption = document.createElement("caption");
  caption.textContent = "Bisherige E2E-Läufe";
  const head = document.createElement("thead");
  const headings = document.createElement("tr");
  for (const name of ["Test", "Ergebnis", "Angefordert", "Beendet"]) {
    const cell = document.createElement("th");
    cell.scope = "col";
    cell.textContent = name;
    headings.append(cell);
  }
  head.append(headings);
  const body = document.createElement("tbody");
  body.append(...runs.map((run) => e2eSummary(run, open)));
  table.append(caption, head, body);
  return table;
}

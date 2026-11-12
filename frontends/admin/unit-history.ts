import type { AdminTestRun } from "./generated/models/AdminTestRun";
import type { AdminUnitHistory } from "./generated/models/AdminUnitHistory";
import { element } from "../shared/elements";
import { activeTest, testReport, testStatus } from "./test-report";

export function unitReports(runs: AdminTestRun[], cancel: (id: number) => void): void {
  const reports = element("#unit-test-reports");
  const expanded = new Map(
    [...reports.querySelectorAll<HTMLDetailsElement>(":scope > details")].map((item) => [
      item.dataset.testRun,
      { open: item.open, cases: [...item.querySelectorAll<HTMLDetailsElement>("details[open]")].map((entry) => entry.dataset.testCases) },
    ]),
  );
  reports.replaceChildren(
    ...runs.map((run, index) => {
      const previous = expanded.get(String(run.id));
      const report = testReport(run, previous?.open ?? index === 0, () => cancel(run.id));
      if (previous) {
        for (const entry of report.querySelectorAll<HTMLDetailsElement>("details[data-test-cases]")) {
          entry.open = previous.cases.includes(entry.dataset.testCases);
        }
      }
      return report;
    }),
  );
  if (!runs.length) reports.textContent = "Noch keine Unit-Testläufe vorhanden.";
}

export function unitHistoryPage(data: AdminUnitHistory): void {
  element("#unit-history-status").textContent = `${data.total} Unit-Testläufe. Bestanden, fehlgeschlagen und abgebrochen bleiben im Verlauf.`;
  element("#unit-history-page").textContent = `Seite ${data.page} von ${Math.max(1, Math.ceil(data.total / data.page_size))}`;
  element<HTMLButtonElement>("#unit-history-previous").disabled = data.page === 1;
  element<HTMLButtonElement>("#unit-history-next").disabled = data.page * data.page_size >= data.total;
}

export function unitActive(runs: AdminTestRun[], open: () => void, cancel: (id: number) => void): void {
  const container = element("#unit-test-active");
  const active = runs.filter(activeTest);
  const changed = container.dataset.unitRuns !== active.map((run) => run.id).join(",");
  if (!changed) {
    for (const run of active) {
      const section = element(`#unit-test-active [data-unit-active="${run.id}"]`);
      updateActive(section, run);
    }
    return;
  }
  container.dataset.unitRuns = active.map((run) => run.id).join(",");
  const restoreFocus = container.contains(document.activeElement);
  const values = active.map((run) => {
    const section = document.createElement("section");
    section.dataset.unitActive = String(run.id);
    const status = document.createElement("p");
    const progress = document.createElement("progress");
    progress.setAttribute("aria-label", "Fortschritt des aktiven Unit-Testlaufs");
    const details = document.createElement("button");
    details.type = "button";
    details.className = "secondary";
    details.textContent = "Im Verlauf öffnen";
    details.addEventListener("click", open);
    const stop = document.createElement("button");
    stop.type = "button";
    stop.className = "secondary";
    stop.textContent = "Test abbrechen";
    stop.dataset.unitCancel = String(run.id);
    stop.addEventListener("click", () => cancel(run.id));
    section.append(status, progress, details, stop);
    updateActive(section, run);
    return section;
  });
  container.replaceChildren(...values);
  if (restoreFocus) document.querySelector<HTMLButtonElement>('[id^="unit-tab-"][aria-selected="true"]')?.focus();
}

function updateActive(section: HTMLElement, run: AdminTestRun): void {
  const completed = run.checks.filter((check) => ["PASSED", "FAILED"].includes(check.status)).length;
  const status = section.querySelector("p");
  const progress = section.querySelector("progress");
  const stop = section.querySelector<HTMLButtonElement>("button[data-unit-cancel]");
  if (!status || !progress || !stop) throw new Error("Aktive Unit-Testanzeige unvollständig");
  status.textContent = `Unit-Testlauf #${run.id} · ${testStatus(run.status)} · ${completed} von ${run.total} Prüfungen abgeschlossen`;
  progress.max = run.total;
  progress.value = completed;
  stop.disabled = run.status === "CANCELLING";
}

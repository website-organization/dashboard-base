import type { E2EDefinition } from "./generated/models/E2EDefinition";
import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import { e2eStatus } from "./e2e-history-render";
import { e2eDialogFocus } from "./e2e-dialog-focus";
import { objectDialog } from "./object-dialog";

export function e2eAction(label: string, id: string, action: () => void): HTMLButtonElement {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.id = id;
  button.textContent = label;
  button.addEventListener("click", action);
  return button;
}

function description(test: E2EDefinition, open: (run: E2ERunSummary) => void): void {
  const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const content = document.createElement("div");
  const explanation = document.createElement("p");
  explanation.textContent = test.description;
  const prerequisite = document.createElement("p");
  prerequisite.textContent = test.ready ? "✓ Voraussetzungen erfüllt." : `○ Nicht startbar: ${test.unavailable_reason ?? "Voraussetzungen fehlen."}`;
  const title = document.createElement("h3");
  title.textContent = "Geprüfter Ablauf";
  const steps = document.createElement("ol");
  for (const step of test.steps) {
    const item = document.createElement("li");
    item.textContent = step;
    steps.append(item);
  }
  content.append(explanation, prerequisite, title, steps);
  const last = test.last_run;
  if (last) content.append(e2eAction("Letzten abgeschlossenen Bericht öffnen", `e2e-definition-last-${test.id}`, () => open(last)));
  const dialog = objectDialog(test.name, content);
  dialog.classList.add("e2e-run-dialog");
  e2eDialogFocus(dialog);
  dialog.addEventListener("close", () => (opener?.isConnected ? opener : document.getElementById(`e2e-definition-${test.id}`))?.focus());
}

function row(test: E2EDefinition, selected: Set<string>, start: (ids: string[]) => void, open: (run: E2ERunSummary) => void): HTMLElement {
  const result = document.createElement("tr");
  const choice = document.createElement("input");
  choice.type = "checkbox";
  choice.value = test.id;
  choice.id = `e2e-choice-${test.id}`;
  choice.checked = selected.has(test.id);
  choice.setAttribute("aria-label", `${test.name} auswählen`);
  const name = e2eAction(test.name, `e2e-definition-${test.id}`, () => description(test, open));
  const last = document.createElement("span");
  last.className = `e2e-status e2e-status-${test.last_run?.status.toLowerCase() ?? "unexecuted"}`;
  last.textContent = test.last_run ? e2eStatus(test.last_run.status) : "○ Noch nicht ausgeführt";
  const when = test.last_run?.completed_at ? new Date(test.last_run.completed_at).toLocaleString("de-DE") : "—";
  const ready = test.ready ? "✓ Startbereit" : `○ ${test.unavailable_reason ?? "Voraussetzungen fehlen."}`;
  const single = e2eAction("Einzeln starten", `e2e-start-${test.id}`, () => start([test.id]));
  single.setAttribute("aria-label", `${test.name} einzeln starten`);
  single.disabled = !test.ready;
  single.dataset.e2eReady = String(test.ready);
  const values = [
    ["Auswahl", choice],
    ["Test", name],
    ["Letztes Ergebnis", last],
    ["Beendet", when],
    ["Voraussetzungen", ready],
    ["Aktion", single],
  ] as const;
  for (const [label, value] of values) {
    const cell = document.createElement("td");
    cell.dataset.label = label;
    if (value instanceof HTMLElement) cell.append(value);
    else cell.textContent = value;
    result.append(cell);
  }
  return result;
}

export function e2eCatalogRows(
  definitions: E2EDefinition[],
  selected: Set<string>,
  start: (ids: string[]) => void,
  open: (run: E2ERunSummary) => void,
): HTMLElement[] {
  return [...new Set(definitions.map((test) => test.group))].map((group) => {
    const tests = definitions.filter((test) => test.group === group);
    const section = document.createElement("section");
    section.className = "e2e-catalog-group";
    const header = document.createElement("header");
    const heading = document.createElement("h3");
    heading.textContent = tests[0].group_name;
    const button = e2eAction("Bereich starten", `e2e-group-${group}`, () => start(tests.map((test) => test.id)));
    button.setAttribute("aria-label", `${tests[0].group_name} vollständig starten`);
    button.disabled = tests.some((test) => !test.ready);
    button.dataset.e2eReady = String(!button.disabled);
    header.append(heading, button);
    const table = document.createElement("table");
    table.className = "e2e-history-table e2e-catalog-table";
    const caption = document.createElement("caption");
    caption.textContent = `${tests.length} ${tests.length === 1 ? "Test" : "Tests"} · ${tests[0].group_name}`;
    const head = document.createElement("thead");
    const headings = document.createElement("tr");
    for (const name of ["Auswahl", "Test", "Letztes Ergebnis", "Beendet", "Voraussetzungen", "Aktion"]) {
      const cell = document.createElement("th");
      cell.scope = "col";
      cell.textContent = name;
      headings.append(cell);
    }
    head.append(headings);
    const body = document.createElement("tbody");
    body.append(...tests.map((test) => row(test, selected, start, open)));
    table.append(caption, head, body);
    section.append(header, table);
    return section;
  });
}

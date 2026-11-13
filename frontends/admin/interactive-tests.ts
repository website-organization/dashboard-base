import type { InteractiveTestsApi } from "./generated/apis/InteractiveTestsApi";
import type { InteractiveTestRun } from "./generated/models/InteractiveTestRun";
import { element, onAction, showError } from "../shared/elements";
import { interactiveRun, type InteractiveAction } from "./interactive-render";
import "./interactive-tests.css";

export function interactiveTests(client: InteractiveTestsApi): () => Promise<void> {
  let pending: Promise<void> | undefined;
  let repeat = false;
  let busy = false;
  let active = false;
  let unavailable: string | null = null;
  const requests = new Map<string, string>();
  const versions = new Map<string, string>();
  function buttons(): void {
    element<HTMLButtonElement>("#interactive-start").disabled = busy || active || unavailable !== null;
    for (const button of element("#interactive-runs").querySelectorAll<HTMLButtonElement>("button")) {
      button.disabled = busy || button.dataset.interactiveAllowed !== "true";
    }
  }
  async function control(run: InteractiveTestRun, action: InteractiveAction): Promise<void> {
    if (busy) return;
    busy = true;
    buttons();
    try {
      await client.controlInteractiveTest({ identifier: run.id, action, controlInteractiveTestRequest: { revision: run.revision, confirmed: true } });
      await refresh();
    } finally {
      busy = false;
      buttons();
    }
  }
  async function load(): Promise<void> {
    const data = await client.getInteractiveTests();
    active = data.runs.some((run) => !run.cleaned);
    unavailable = data.prerequisite_error;
    const container = element("#interactive-runs");
    const focused = document.activeElement?.id;
    const present = new Set(data.runs.map((run) => run.id));
    for (const identifier of versions.keys()) {
      if (present.has(identifier)) continue;
      container.querySelector(`[data-run-id="${identifier}"]`)?.remove();
      versions.delete(identifier);
    }
    for (const [index, run] of data.runs.entries()) {
      const version = JSON.stringify(run);
      if (versions.get(run.id) === version) continue;
      const previous = container.querySelector<HTMLElement>(`[data-run-id="${run.id}"]`);
      const open = previous?.querySelector("details")?.open ?? false;
      const card = interactiveRun(run, (value, action) => void control(value, action).catch(showError));
      const details = card.querySelector("details");
      if (details) details.open = open;
      if (previous) previous.replaceWith(card);
      else container.insertBefore(card, container.children[index] ?? null);
      versions.set(run.id, version);
    }
    if (focused?.startsWith("interactive-")) document.getElementById(focused)?.focus();
    element("#interactive-status").textContent = unavailable ?? (active ? "Lauf gespeichert. Die Ansicht wird automatisch aktualisiert." : "Bereit.");
    buttons();
  }
  function refresh(): Promise<void> {
    if (pending) {
      repeat = true;
      return pending;
    }
    pending = (async () => {
      do {
        repeat = false;
        await load();
      } while (repeat);
    })().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  onAction("#interactive-start", async () => {
    if (busy) return;
    const value = element<HTMLSelectElement>("#interactive-mode").value;
    if (value !== "INTERACTIVE" && value !== "AUTOMATIC") throw new Error("Bitte eine Betriebsart wählen.");
    const key = requests.get(value) ?? crypto.randomUUID().replaceAll("-", "");
    requests.set(value, key);
    busy = true;
    buttons();
    try {
      await client.startInteractiveTest({ startInteractiveTestRequest: { mode: value, request_key: key, confirmed: true } });
      requests.delete(value);
      await refresh();
    } finally {
      busy = false;
      buttons();
    }
  });
  onAction("#interactive-refresh", refresh);
  return refresh;
}

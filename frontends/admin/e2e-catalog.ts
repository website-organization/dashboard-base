import type { E2ETestsApi } from "./generated/apis/E2ETestsApi";
import type { E2EDefinition } from "./generated/models/E2EDefinition";
import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import { element, onAction } from "../shared/elements";
import { e2eCatalogRows } from "./e2e-catalog-render";
import { e2eSelections } from "./e2e-selections";
import "./e2e-catalog.css";

export function e2eCatalog(client: E2ETestsApi, open: (run: E2ERunSummary) => void): () => Promise<void> {
  let definitions: E2EDefinition[] = [];
  let version = "";
  let busy = false;
  let pending: Promise<void> | undefined;
  let timer: ReturnType<typeof setTimeout> | undefined;
  const requests = new Map<string, string>();
  const selected = new Set<string>();
  const queue = e2eSelections(client, open);
  function failed(error: unknown): void {
    element("#e2e-catalog-status").textContent = error instanceof Error ? error.message : "Testauswahl konnte nicht geladen werden.";
  }
  function controls(): void {
    const chosen = definitions.filter((test) => selected.has(test.id));
    element<HTMLButtonElement>("#e2e-start-selected").disabled = busy || !chosen.length || chosen.some((test) => !test.ready);
    element<HTMLButtonElement>("#e2e-start-all").disabled = busy || !definitions.length || definitions.some((test) => !test.ready);
    for (const button of element("#e2e-catalog-list").querySelectorAll<HTMLButtonElement>("[data-e2e-ready]")) {
      button.disabled = busy || button.dataset.e2eReady !== "true";
    }
  }
  async function start(ids: string[]): Promise<void> {
    if (busy) return;
    if (!ids.length) throw new Error("Bitte mindestens einen E2E-Test auswählen.");
    const selection = JSON.stringify(ids);
    const key = requests.get(selection) ?? crypto.randomUUID().replaceAll("-", "");
    requests.set(selection, key);
    busy = true;
    controls();
    try {
      const sequence = await client.startE2ESelection({ e2ESelectionRequest: { test_ids: new Set(ids), request_key: key, confirmed: true } });
      requests.delete(selection);
      element("#e2e-catalog-status").textContent = `Auswahl ${sequence.id} mit ${ids.length} Tests dauerhaft eingeplant.`;
      await queue.refresh();
    } finally {
      busy = false;
      controls();
    }
  }
  async function load(): Promise<void> {
    try {
      const catalog = await client.getE2ECatalog();
      const serialized = JSON.stringify(catalog.tests);
      if (serialized !== version) {
        const focused = document.activeElement?.id;
        if (!version) for (const test of catalog.tests) selected.add(test.id);
        definitions = catalog.tests;
        element("#e2e-catalog-list").replaceChildren(...e2eCatalogRows(definitions, selected, (ids) => void start(ids).catch(failed), open));
        version = serialized;
        if (focused?.startsWith("e2e-")) document.getElementById(focused)?.focus();
      }
      controls();
      await queue.refresh();
    } catch (error) {
      failed(error);
    } finally {
      timer = setTimeout(() => void refresh(), 5000);
    }
  }
  function refresh(): Promise<void> {
    if (pending) return pending;
    clearTimeout(timer);
    pending = load().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  element("#e2e-catalog-list").addEventListener("change", (event) => {
    if (!(event.target instanceof HTMLInputElement) || event.target.type !== "checkbox") return;
    if (event.target.checked) selected.add(event.target.value);
    else selected.delete(event.target.value);
    controls();
  });
  onAction("#e2e-start-selected", () => start(definitions.filter((test) => selected.has(test.id)).map((test) => test.id)));
  onAction("#e2e-start-all", () => start(definitions.map((test) => test.id)));
  onAction("#e2e-catalog-refresh", refresh);
  window.addEventListener("pagehide", () => clearTimeout(timer), { once: true });
  return refresh;
}

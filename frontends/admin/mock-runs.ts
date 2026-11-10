import type { MockRunsApi } from "./generated/apis/MockRunsApi";
import { element, onAction } from "../shared/elements";
import { activeMockRun, mockLabel } from "./mock-run-labels";
import { renderMockRun } from "./mock-run-render";
import "./mock-runs.css";

export function mockRuns(client: MockRunsApi): () => Promise<void> {
  let requestKey = crypto.randomUUID().replaceAll("-", "");
  let activeId: string | null = null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let pending: Promise<void> | undefined;
  async function load(): Promise<void> {
    const data = await client.getMockRuns();
    const active = data.runs.find((run) => activeMockRun(run.status));
    activeId = active?.id ?? null;
    const start = element<HTMLButtonElement>("#mock-run-start");
    start.disabled = !data.runtime_ready || !!active;
    const cancel = element<HTMLButtonElement>("#mock-run-cancel");
    cancel.hidden = !active;
    cancel.disabled = active?.status === "RESETTING";
    const state = element("#mock-run-status");
    state.textContent = active
      ? `${mockLabel(active.status)}: ${mockLabel(active.stage)}. Fortschritt wird automatisch aktualisiert.`
      : data.runtime_ready
        ? "Bereit für einen vollständigen Test der beiden eigenen Testkunden."
        : "Der Browser-Prüfer ist noch nicht bereit. Der Test kann noch nicht starten.";
    const list = element("#mock-runs");
    const expanded = new Set([...list.querySelectorAll<HTMLDetailsElement>("details[open]")].map((item) => item.dataset.runId));
    const previous = new Set([...list.querySelectorAll<HTMLDetailsElement>("details")].map((item) => item.dataset.runId));
    list.replaceChildren(...data.runs.map((run, index) => renderMockRun(run, expanded.has(run.id) || (!previous.has(run.id) && index === 0))));
    if (active || !data.runtime_ready) timer = setTimeout(() => void refresh().catch(showFailure), 5000);
  }
  function showFailure(error: unknown): void {
    element("#mock-run-status").textContent = error instanceof Error ? error.message : "Der Teststatus konnte nicht geladen werden.";
    timer = setTimeout(() => void refresh().catch(showFailure), 5000);
  }
  function refresh(): Promise<void> {
    if (pending) return pending;
    clearTimeout(timer);
    pending = load().finally(() => {
      pending = undefined;
    });
    return pending;
  }
  onAction("#mock-run-refresh", refresh);
  onAction("#mock-run-start", async () => {
    await client.startMockRun({ mockRunRequest: { request_key: requestKey, confirmed: true } });
    requestKey = crypto.randomUUID().replaceAll("-", "");
    await refresh();
  });
  onAction("#mock-run-cancel", async () => {
    if (!activeId) return;
    await client.cancelMockRun({ runId: activeId, testCancellationRequest: { confirmed: true } });
    await refresh();
  });
  return refresh;
}

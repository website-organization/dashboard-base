import type { AdminTestsApi } from "./generated/apis/AdminTestsApi";
import type { E2ETestsApi } from "./generated/apis/E2ETestsApi";
import type { MockRunsApi } from "./generated/apis/MockRunsApi";
import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import { element, onAction } from "../shared/elements";
import { e2eName, e2eStatus, e2eTable } from "./e2e-history-render";
import { e2eRunDialog } from "./e2e-run-dialog";
import { sectionNavigation } from "./section-navigation";
import "./e2e-tests.css";
import { e2eProgress } from "./e2e-progress";

interface E2EClients {
  history: E2ETestsApi;
  tests: AdminTestsApi;
  websites: MockRunsApi;
}
type HistoryParameters = NonNullable<Parameters<E2ETestsApi["getE2EHistory"]>[0]>;

export function e2eHistory(clients: E2EClients): { refresh: () => Promise<void>; open: (run: E2ERunSummary) => void } {
  const parameters: HistoryParameters = { page: 1, pageSize: 10 };
  let timer: ReturnType<typeof setTimeout> | undefined;
  let revision = 0;
  let historyVersion = "";
  let refreshDetails = (): Promise<void> => Promise.resolve();
  sectionNavigation("e2e", [
    { id: "catalog", label: "Katalog", content: "" },
    { id: "history", label: "Verlauf", content: "" },
  ]);
  async function cancel(run: E2ERunSummary): Promise<void> {
    element("#e2e-action-status").textContent = "";
    if (run.scenario === "website-flow") {
      await clients.websites.cancelMockRun({ runId: run.id.slice(8), testCancellationRequest: { confirmed: true } });
    } else {
      await clients.tests.cancelAdminTest({ identifier: Number(run.id.slice(5)), testCancellationRequest: { confirmed: true } });
    }
    await refresh();
  }
  function open(run: E2ERunSummary): void {
    refreshDetails = e2eRunDialog(clients.history, run, () => cancel(run));
  }
  function active(runs: E2ERunSummary[]): void {
    const items = runs.map((run) => {
      const item = document.createElement("section");
      const status = document.createElement("p");
      const seconds = Math.max(0, Math.floor((Date.now() - Date.parse(run.requested_at)) / 1000));
      const elapsed = `${Math.floor(seconds / 60)} Min. ${seconds % 60} Sek.`;
      status.textContent = `${e2eName(run.scenario)} · ${e2eStatus(run.status)} · angefordert vor ${elapsed}`;
      const details = document.createElement("button");
      details.type = "button";
      details.className = "secondary";
      details.textContent = "Details";
      details.addEventListener("click", () => open(run));
      const stop = document.createElement("button");
      stop.type = "button";
      stop.className = "secondary";
      stop.textContent = "Beenden & bereinigen";
      stop.disabled = ["RESETTING", "CANCELLING"].includes(run.status);
      stop.addEventListener("click", () => {
        stop.disabled = true;
        void cancel(run).catch((error: unknown) => {
          element("#e2e-action-status").textContent = error instanceof Error ? error.message : "Testende fehlgeschlagen.";
          stop.disabled = false;
        });
      });
      item.append(status, e2eProgress(run), details, stop);
      return item;
    });
    element("#e2e-active").replaceChildren(...items);
  }
  async function refresh(): Promise<void> {
    const current = ++revision;
    clearTimeout(timer);
    try {
      const data = await clients.history.getE2EHistory({ ...parameters });
      if (current !== revision) return;
      const serialized = JSON.stringify(data.items);
      if (serialized !== historyVersion) {
        const focused = document.activeElement?.id;
        element("#e2e-history-list").replaceChildren(e2eTable(data.items, open));
        historyVersion = serialized;
        if (focused?.startsWith("e2e-details-")) document.getElementById(focused)?.focus();
      }
      element("#e2e-history-status").textContent = `${data.total} E2E-Läufe für die gewählten Filter.`;
      element("#e2e-history-page").textContent = `Seite ${data.page} von ${Math.max(1, Math.ceil(data.total / data.page_size))}`;
      element<HTMLButtonElement>("#e2e-history-previous").disabled = data.page === 1;
      element<HTMLButtonElement>("#e2e-history-next").disabled = data.page * data.page_size >= data.total;
      active(data.active);
      await refreshDetails();
    } catch (error) {
      if (current === revision) element("#e2e-history-status").textContent = error instanceof Error ? error.message : "Verlauf nicht verfügbar.";
    } finally {
      if (current === revision) timer = setTimeout(() => void refresh(), 5000);
    }
  }
  element<HTMLFormElement>("#e2e-history-filters").addEventListener("submit", (event) => {
    event.preventDefault();
    parameters.scenario = element<HTMLSelectElement>("#e2e-history-scenario").value as HistoryParameters["scenario"];
    parameters.status = element<HTMLSelectElement>("#e2e-history-result").value as HistoryParameters["status"];
    parameters.fromDate = element<HTMLInputElement>("#e2e-history-from").value || undefined;
    parameters.toDate = element<HTMLInputElement>("#e2e-history-to").value || undefined;
    parameters.page = 1;
    void refresh();
  });
  onAction("#e2e-history-refresh", refresh);
  onAction("#e2e-history-previous", async () => {
    parameters.page = Math.max(1, (parameters.page ?? 1) - 1);
    await refresh();
  });
  onAction("#e2e-history-next", async () => {
    parameters.page = (parameters.page ?? 1) + 1;
    await refresh();
  });
  window.addEventListener("pagehide", () => clearTimeout(timer), { once: true });
  return { refresh, open };
}

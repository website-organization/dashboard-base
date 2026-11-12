import type { E2ETestsApi } from "./generated/apis/E2ETestsApi";
import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import type { E2ESequence } from "./generated/models/E2ESequence";
import { element, onAction } from "../shared/elements";
import { e2eSequenceCard } from "./e2e-sequence-render";

export function e2eSelections(client: E2ETestsApi, open: (run: E2ERunSummary) => void): { refresh: () => Promise<void> } {
  let page = 1;
  let revision = 0;
  const versions = new Map<string, string>();
  function failed(error: unknown): void {
    element("#e2e-action-status").textContent = error instanceof Error ? error.message : "Auswahlauftrag konnte nicht aktualisiert werden.";
  }
  async function cancel(identifier: number): Promise<void> {
    element("#e2e-action-status").textContent = "";
    const button = document.getElementById(`e2e-selection-cancel-${identifier}`) as HTMLButtonElement | null;
    if (button) button.disabled = true;
    try {
      await client.cancelE2ESelection({ identifier, testCancellationRequest: { confirmed: true } });
      await refresh();
    } catch (error) {
      if (button?.isConnected) button.disabled = false;
      throw error;
    }
  }
  function render(target: string, sequences: E2ESequence[]): void {
    const version = JSON.stringify(sequences);
    if (versions.get(target) === version) return;
    const container = element(target);
    const expanded = new Set([...container.querySelectorAll<HTMLDetailsElement>("details[open]")].map((item) => item.dataset.sequenceId));
    const focused = document.activeElement?.id;
    const items = sequences.map((sequence) =>
      e2eSequenceCard(
        sequence,
        (identifier) =>
          void client
            .getE2ERun({ identifier })
            .then((run) => open(run.summary))
            .catch(failed),
        (identifier) => void cancel(identifier).catch(failed),
        expanded.has(String(sequence.id)),
      ),
    );
    container.replaceChildren(...items);
    versions.set(target, version);
    if (focused && !document.getElementById(focused)?.isConnected && sequences.length)
      container.querySelector<HTMLElement>("button, summary")?.focus();
    else if (focused && container.querySelector(`#${focused}`)) document.getElementById(focused)?.focus();
  }
  async function refresh(): Promise<void> {
    const current = ++revision;
    try {
      const data = await client.getE2ESequences({ page, pageSize: 10 });
      if (current !== revision) return;
      render("#e2e-sequence-active", data.active);
      render(
        "#e2e-sequence-history",
        data.items.filter((sequence) => !data.active.some((active) => active.id === sequence.id)),
      );
      element("#e2e-sequence-status").textContent =
        `${data.total} Auswahlaufträge · ${data.active.length} aktiv. Aktive Aufträge stehen über dem Katalog.`;
      element("#e2e-sequence-page").textContent = `Seite ${data.page} von ${Math.max(1, Math.ceil(data.total / data.page_size))}`;
      element<HTMLButtonElement>("#e2e-sequence-previous").disabled = data.page <= 1;
      element<HTMLButtonElement>("#e2e-sequence-next").disabled = data.page * data.page_size >= data.total;
    } catch (error) {
      if (current === revision) failed(error);
    }
  }
  onAction("#e2e-sequence-previous", async () => {
    page = Math.max(1, page - 1);
    await refresh();
  });
  onAction("#e2e-sequence-next", async () => {
    page += 1;
    await refresh();
  });
  return { refresh };
}

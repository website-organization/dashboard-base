import type { E2ETestsApi } from "./generated/apis/E2ETestsApi";
import type { E2ERunDetail } from "./generated/models/E2ERunDetail";
import type { E2ERunSummary } from "./generated/models/E2ERunSummary";
import { objectDialog } from "./object-dialog";
import { e2eName, e2eStatus } from "./e2e-history-render";
import { e2eGallery } from "./e2e-gallery";
import { e2eDialogFocus } from "./e2e-dialog-focus";
import { renderMockRun } from "./mock-run-render";
import { sectionLayout, sectionNavigation } from "./section-navigation";
import { testReport } from "./test-report";
import { e2eReportMetadata } from "./e2e-report-metadata";

export function e2eRunDialog(client: E2ETestsApi, summary: E2ERunSummary, cancel: () => Promise<void>): () => Promise<void> {
  const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
  const body = document.createElement("div");
  const panels = [
    { id: "flow", label: "Ablauf", content: "" },
    { id: "images", label: "Screenshots", content: "" },
    { id: "log", label: "Protokoll", content: "" },
  ];
  body.innerHTML =
    `<p id="e2e-report-status" role="status" aria-live="polite"></p><div id="e2e-report-metadata"></div>
<button id="e2e-report-cancel" class="secondary" type="button">Beenden &amp; bereinigen</button>` +
    sectionLayout("e2e-report", "Berichtsansichten", panels);
  const dialog = objectDialog(`${e2eName(summary.scenario)} · ${summary.id}`, body);
  dialog.classList.add("e2e-run-dialog");
  e2eDialogFocus(dialog);
  sectionNavigation("e2e-report", panels);
  const state = body.querySelector<HTMLParagraphElement>("#e2e-report-status")!;
  const stop = body.querySelector<HTMLButtonElement>("#e2e-report-cancel")!;
  stop.hidden = true;
  let previous = "";
  function render(run: E2ERunDetail): void {
    state.textContent = `${e2eStatus(run.summary.status)} · angefordert ${new Date(run.summary.requested_at).toLocaleString("de-DE")}`;
    stop.hidden = ["PASSED", "FAILED", "CANCELLED"].includes(run.summary.status);
    stop.disabled = ["RESETTING", "CANCELLING"].includes(run.summary.status);
    const flow = run.lead ? testReport(run.lead, true, () => undefined) : run.website ? renderMockRun(run.website, true) : null;
    if (flow) {
      flow.querySelector("summary")?.remove();
      flow.querySelectorAll("button, .mock-evidence").forEach((item) => item.remove());
      body.querySelector("#e2e-report-panel-flow")!.replaceChildren(...flow.children);
    }
    body.querySelector("#e2e-report-panel-images")!.replaceChildren(e2eGallery(run));
    const log = document.createElement("pre");
    log.textContent = JSON.stringify(run, null, 2);
    const download = document.createElement("button");
    download.type = "button";
    download.className = "secondary";
    download.textContent = "Vollständigen Bericht herunterladen";
    download.addEventListener("click", () => {
      const url = URL.createObjectURL(new Blob([JSON.stringify(run, null, 2)], { type: "application/json" }));
      const link = document.createElement("a");
      link.href = url;
      link.download = `e2e-bericht-${run.summary.id}.json`;
      link.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });
    body.querySelector("#e2e-report-panel-log")!.replaceChildren(download, log);
  }
  async function refresh(): Promise<void> {
    if (!dialog.isConnected || document.querySelector(".e2e-image-dialog")) return;
    try {
      const run = await client.getE2ERun({ identifier: summary.id });
      if (!dialog.isConnected || document.querySelector(".e2e-image-dialog")) return;
      const serialized = JSON.stringify(run);
      body.querySelector("#e2e-report-metadata")!.replaceChildren(e2eReportMetadata(run));
      if (serialized === previous) return;
      const scroll = dialog.scrollTop;
      render(run);
      dialog.scrollTop = scroll;
      previous = serialized;
    } catch (error) {
      state.textContent = error instanceof Error ? error.message : "Bericht konnte nicht geladen werden.";
    }
  }
  stop.addEventListener("click", () => {
    stop.disabled = true;
    void cancel()
      .then(refresh)
      .catch((error: unknown) => {
        state.textContent = error instanceof Error ? error.message : "Der Test konnte nicht beendet werden.";
        stop.disabled = false;
      });
  });
  dialog.addEventListener(
    "close",
    () => {
      (opener?.isConnected
        ? opener
        : (document.getElementById(`e2e-details-${summary.id}`) ?? document.getElementById("e2e-history-refresh"))
      )?.focus();
    },
    { once: true },
  );
  void refresh();
  return refresh;
}

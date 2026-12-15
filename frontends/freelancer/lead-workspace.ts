import { liveLeads } from "./lead-live";
import type { LeadsApi } from "./generated/apis/LeadsApi";
import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { LeadWorkflow } from "./generated/models/LeadWorkflow";
import type { TargetRecord } from "./generated/models/TargetRecord";
import type { ProgressApi } from "./generated/apis/ProgressApi";
import { leadMetrics } from "./lead-metrics";
import { mobileLead } from "./lead-mobile";
import { leadTable } from "./lead-table";
import { leadStatistics } from "./lead-statistics";
import { leadDialog } from "./lead-dialog";
import { element, onAction, showError } from "../shared/elements";

export async function startLeadWorkspace(api: LeadsApi, progress: ProgressApi): Promise<void> {
  let records: TargetRecord[] = [];
  let workflow: LeadWorkflow = { revision: 0, undo_target_id: null, focus_target_id: null };
  let busy = true;
  let refreshRevision = 0;
  let draftRevision: number | null = null;
  const drafts = new Map<number, LeadDecisionChange>();
  const statistics = leadStatistics(progress);
  const dialog = leadDialog();

  function notice(message: string): void {
    element("#notice").textContent = message;
    element("#notice").setAttribute("role", "status");
  }

  function updateDraftCount(): void {
    const unavailable = [...drafts.keys()].some((id) => !records.some((record) => record.id === id));
    element("#draft-count").textContent = unavailable
      ? "Ein bearbeiteter Lead wurde neu zugeordnet. Ihre Eingabe bleibt erhalten; Speichern ist für diesen Stand gesperrt."
      : drafts.size
        ? `${drafts.size} nicht gespeicherte Änderungen am Desktop.`
        : "Alle Änderungen gespeichert.";
    element<HTMLButtonElement>("#save-leads").disabled = busy || !drafts.size || unavailable;
  }

  function draftChanged(decision: LeadDecisionChange): void {
    if (!drafts.size) draftRevision = workflow.revision;
    const original = records.find((record) => record.id === decision.target_id);
    if (decision.status === "NOT_CALLED" && original?.telephone_status === "NOT_CALLED") drafts.delete(decision.target_id);
    else drafts.set(decision.target_id, decision);
    if (!drafts.size) draftRevision = null;
    element(`#desktop-lead-${decision.target_id}`).classList.toggle("lead-draft", drafts.has(decision.target_id));
    updateDraftCount();
  }

  async function refresh(): Promise<void> {
    const requested = ++refreshRevision;
    const result = await Promise.all([api.listLeads(), api.getLeadWorkflow()]);
    if (requested === refreshRevision) [records, workflow] = result;
  }

  async function action(callback: () => Promise<void>): Promise<void> {
    if (busy) return;
    busy = true;
    element("#notice").textContent = "";
    element("#notice").removeAttribute("role");
    draw();
    try {
      await callback();
    } catch (error) {
      showError(error);
    } finally {
      busy = false;
      draw();
    }
  }

  function mobileChanged(decision: LeadDecisionChange): void {
    void action(async () => {
      await api.changeLeadStatus({
        targetId: decision.target_id,
        leadStatusRequest: {
          status: decision.status,
          consent: decision.consent,
          revision: workflow.revision,
          undoable: true,
        },
      });
      drafts.delete(decision.target_id);
      await refresh();
      notice("Entscheidung gespeichert.");
    });
  }

  async function reserve(): Promise<void> {
    const result = await api.reserveLeads();
    await refresh();
    notice(result.reserved ? `${result.reserved} neue Leads zugeteilt.` : "Keine weiteren verfügbaren Leads.");
  }

  function draw(): void {
    leadMetrics(records);
    statistics();
    element("#desktop-leads").replaceChildren(leadTable(records, drafts, draftChanged));
    element("#mobile-leads").replaceChildren(
      mobileLead(
        records,
        workflow,
        mobileChanged,
        () => {
          void action(async () => {
            await api.undoLeadDecision({ leadUndoRequest: { revision: workflow.revision } });
            await refresh();
            notice("Die vorherige Entscheidung wurde rückgängig gemacht.");
          });
        },
        () => dialog.close(),
        element("#notice").textContent ?? "",
      ),
    );
    for (const control of element("#lead-workspace").querySelectorAll<HTMLButtonElement | HTMLInputElement | HTMLTextAreaElement>(
      "button:not(.lead-close), input",
    )) {
      control.disabled = busy;
    }
    element("#lead-workspace").setAttribute("aria-busy", String(busy));
    const open = records.filter((lead) => ["NOT_CALLED", "DEFERRED"].includes(lead.telephone_status)).length;
    element<HTMLButtonElement>("#reserve-leads").disabled = busy || open >= 200;
    element("#reserve-state").textContent =
      open >= 200 ? "200 offene Leads vorhanden. Zuerst einen Kontakt bearbeiten." : `${open} von 200 offenen Leads`;
    updateDraftCount();
  }

  onAction("#save-leads", () =>
    action(async () => {
      const result = await api.saveLeadDecisions({
        leadDecisionBatchRequest: { revision: draftRevision ?? workflow.revision, changes: [...drafts.values()] },
      });
      drafts.clear();
      draftRevision = null;
      await refresh();
      notice(`${result.changed} Änderungen gespeichert.`);
    }),
  );
  onAction("#reserve-leads", () => action(reserve));
  window.addEventListener("beforeunload", (event) => {
    if (drafts.size) event.preventDefault();
  });
  liveLeads({ busy: () => busy, version: () => JSON.stringify([records, workflow]), refresh, draw, statistics });
  draw();
  try {
    await refresh();
  } finally {
    busy = false;
    draw();
  }
}

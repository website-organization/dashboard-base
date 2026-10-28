import type { LeadsApi } from "./generated/apis/LeadsApi";
import type { LeadDecisionChange } from "./generated/models/LeadDecisionChange";
import type { LeadWorkflow } from "./generated/models/LeadWorkflow";
import type { TargetRecord } from "./generated/models/TargetRecord";
import { leadMetrics } from "./lead-metrics";
import { mobileLead } from "./lead-mobile";
import { leadTable } from "./lead-table";
import { element, onAction, showError } from "../shared/elements";

export async function startLeadWorkspace(api: LeadsApi): Promise<void> {
  let records: TargetRecord[] = [];
  let workflow: LeadWorkflow = { revision: 0, undo_target_id: null, focus_target_id: null };
  let busy = true;
  const drafts = new Map<number, LeadDecisionChange>();

  function notice(message: string): void {
    element("#notice").textContent = message;
    element("#notice").setAttribute("role", "status");
  }

  function updateDraftCount(): void {
    element("#draft-count").textContent = drafts.size ? `${drafts.size} nicht gespeicherte Änderungen am Desktop.` : "Alle Änderungen gespeichert.";
    element<HTMLButtonElement>("#save-leads").disabled = busy || !drafts.size;
  }

  function draftChanged(decision: LeadDecisionChange): void {
    drafts.set(decision.target_id, decision);
    element(`#desktop-lead-${decision.target_id}`).classList.add("lead-draft");
    updateDraftCount();
  }

  async function refresh(): Promise<void> {
    [records, workflow] = await Promise.all([api.listLeads(), api.getLeadWorkflow()]);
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
          media_consent: decision.media_consent,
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
        () => {
          void action(reserve);
        },
      ),
    );
    for (const control of element("#lead-workspace").querySelectorAll<HTMLButtonElement | HTMLInputElement | HTMLTextAreaElement>(
      "button, input, textarea",
    )) {
      control.disabled = busy;
    }
    element("#lead-workspace").setAttribute("aria-busy", String(busy));
    updateDraftCount();
  }

  onAction("#save-leads", () =>
    action(async () => {
      const result = await api.saveLeadDecisions({ leadDecisionBatchRequest: { revision: workflow.revision, changes: [...drafts.values()] } });
      drafts.clear();
      await refresh();
      notice(`${result.changed} Änderungen gespeichert.`);
    }),
  );
  onAction("#reserve-desktop", () => action(reserve));
  window.addEventListener("beforeunload", (event) => {
    if (drafts.size) event.preventDefault();
  });
  draw();
  try {
    await refresh();
  } finally {
    busy = false;
    draw();
  }
}

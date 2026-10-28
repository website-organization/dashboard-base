import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { AdminCustomer } from "./generated/models/AdminCustomer";
import type { WebsiteManualChecks } from "./generated/models/WebsiteManualChecks";
import { onAction } from "../shared/elements";

const checks: Record<keyof WebsiteManualChecks, string> = {
  desktop_navigation: "Desktop: Navigation",
  desktop_layout: "Desktop: Darstellung",
  desktop_media: "Desktop: Medien",
  desktop_functions: "Desktop: Funktionen",
  mobile_navigation: "Mobil: Navigation",
  mobile_layout: "Mobil: Darstellung",
  mobile_media: "Mobil: Medien",
  mobile_functions: "Mobil: Funktionen",
};

export function customerApproval(target: HTMLElement, customer: AdminCustomer, client: AdminCustomersApi, changed: () => Promise<void>): void {
  const state = customer.approval;
  if (customer.category !== "PAID_WAITING_APPROVAL" || !state?.can_approve) {
    target.textContent = state?.reason ?? "Aktuell keine Freigabe möglich.";
    return;
  }
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Aktuelle Version prüfen und freigeben";
  details.append(summary);
  const version = document.createElement("p");
  version.textContent = `Stand ${state.commit?.slice(0, 8) ?? "—"} · Veröffentlichung ${state.sequence ?? "—"}`;
  details.append(version);
  const form = document.createElement("form");
  form.id = `customer-approval-${customer.slug}`;
  const inputs = new Map<string, HTMLInputElement>();
  for (const [name, description] of [...Object.entries(checks), ["confirmed", "Diesen bezahlten Kunden ausdrücklich freigeben"]]) {
    const label = document.createElement("label");
    const input = document.createElement("input");
    input.type = "checkbox";
    input.required = true;
    label.append(input, document.createTextNode(description));
    form.append(label);
    inputs.set(name, input);
  }
  const submit = document.createElement("button");
  submit.type = "submit";
  submit.textContent = "Kunde freigeben";
  const result = document.createElement("p");
  result.setAttribute("aria-live", "polite");
  form.append(submit, result);
  details.append(form);
  target.append(details);
  onAction(`#${form.id}`, async () => {
    if (state.build_id === null || state.commit === null || state.sequence === null) throw new Error("Aktuelle Website-Version fehlt.");
    const checked = (name: string): boolean => inputs.get(name)?.checked === true;
    result.textContent = "Freigabe wird gespeichert …";
    try {
      await client.approvePaidCustomer({
        customerId: customer.customer_id,
        websiteApprovalRequest: {
          build_id: state.build_id,
          commit: state.commit,
          sequence: state.sequence,
          confirmed: checked("confirmed"),
          checks: {
            desktop_navigation: checked("desktop_navigation"),
            desktop_layout: checked("desktop_layout"),
            desktop_media: checked("desktop_media"),
            desktop_functions: checked("desktop_functions"),
            mobile_navigation: checked("mobile_navigation"),
            mobile_layout: checked("mobile_layout"),
            mobile_media: checked("mobile_media"),
            mobile_functions: checked("mobile_functions"),
          },
        },
      });
      result.textContent = "Kunde für diese Website-Version freigegeben.";
      await changed();
    } catch (error) {
      result.textContent = error instanceof Error ? error.message : "Freigabe fehlgeschlagen.";
      submit.disabled = true;
      throw error;
    }
  });
}

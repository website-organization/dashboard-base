import type { AdminCustomer } from "./generated/models/AdminCustomer";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { MailApi } from "./generated/apis/MailApi";
import { cell } from "../shared/elements";
import { actionLink } from "./action-link";
import { openLead } from "./lead-details";
import { mailDetails } from "./mail-details";
import { mailHistory } from "./mail-history";
import { copyIdentifier } from "./website-copy";
import { livePreparationStatus } from "./customer-stages";
import { describeHealth } from "./website-health";

export function customerRow(
  row: HTMLTableRowElement,
  customer: AdminCustomer,
  targets: TargetsApi,
  mail: MailApi,
  website: (slug: string) => Promise<void>,
): void {
  row.insertCell().append(actionLink(customer.contact_person || customer.customer_id, () => openLead(targets, customer.target_id)));
  if (customer.category === "PAID_DNS_PENDING") cell(row, customer.phone_number);
  if (customer.category !== "DEMO_REVIEW" && customer.category !== "DEMO_PREPARING") {
    const identity = cell(row, customer.customer_id);
    const feedback = document.createElement("span");
    feedback.className = "copy-feedback";
    feedback.setAttribute("role", "status");
    identity.append(
      document.createElement("br"),
      actionLink("ID kopieren", () => copyIdentifier(customer.customer_id, feedback)),
      feedback,
    );
    const messages = row.insertCell();
    const delivery = customer.preview_delivery_id;
    if (customer.category === "MAIL_SENT" && delivery) messages.append(actionLink(String(delivery), () => mailDetails(mail, delivery)));
    else messages.append(actionLink("anzeigen", () => mailHistory(mail, customer.customer_id)));
  }
  const link = document.createElement("a");
  link.href = customer.customer_url;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  link.textContent = "Kundenseite öffnen";
  row.insertCell().append(link);
  if (customer.category === "DEMO_REVIEW" || customer.category === "DEMO_PREPARING") {
    const health = cell(row, describeHealth(customer.preview_health));
    health.className = customer.preview_health.status === "PASSED" && !customer.preview_health.stale ? "health-passed" : "health-failed";
    if (customer.category === "DEMO_PREPARING") {
      const reason = document.createElement("p");
      reason.className = "hint";
      reason.textContent = customer.approval?.reason ?? "Demo ist noch nicht bereit zur Abnahme.";
      row.cells[1]?.append(reason);
    }
  }
  if (customer.category === "LIVE_PREPARING") cell(row, livePreparationStatus(customer.domain_status));
  if (customer.category === "LIVE") row.insertCell().append(actionLink("anzeigen", () => website(customer.slug)));
}

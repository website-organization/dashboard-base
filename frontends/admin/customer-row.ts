import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { AdminCustomer } from "./generated/models/AdminCustomer";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { MailApi } from "./generated/apis/MailApi";
import { cell, showError } from "../shared/elements";
import { actionLink } from "./action-link";
import { openLead } from "./lead-details";
import { mailDetails } from "./mail-details";
import { mailHistory } from "./mail-history";
import { copyIdentifier } from "./website-copy";
import { customerColumns, livePreparationStatus } from "./customer-stages";
import { describeHealth } from "./website-health";

export function customerRow(
  row: HTMLTableRowElement,
  customer: AdminCustomer,
  targets: TargetsApi,
  mail: MailApi,
  website: (slug: string) => Promise<void>,
  api: AdminCustomersApi,
  refresh: () => Promise<void>,
): void {
  row.insertCell().append(actionLink(customer.contact_person || customer.customer_id, () => openLead(targets, customer.target_id)));
  if (customer.category === "PAID_DNS_PENDING") cell(row, customer.phone_number);
  const preparation = ["DEMO_NOT_STARTED", "DEMO_REVIEW", "DEMO_PREPARING", "DEMO_UPDATING"].includes(customer.category);
  if (!preparation) {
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
  if (customer.category === "DEMO_REVIEW") {
    const health = cell(row, describeHealth(customer.preview_health));
    health.className = customer.preview_health.status === "PASSED" && !customer.preview_health.stale ? "health-passed" : "health-failed";
  }
  if (customer.category === "DEMO_PREPARING" || customer.category === "DEMO_UPDATING") {
    link.textContent = "Vorbereitung öffnen";
    cell(row, `Website-Auftrag ${customer.work.map((id) => "#" + id).join(", ")} wird bearbeitet.`);
  }
  if (customer.category === "DEMO_NOT_STARTED") {
    link.textContent = "Vorbereitung öffnen";
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = "Demo erstellen";
    button.addEventListener("click", () => {
      button.disabled = true;
      void api
        .createCustomerDemo({ customerId: customer.customer_id, body: {} })
        .then(refresh)
        .catch(showError)
        .finally(() => {
          button.disabled = false;
        });
    });
    const remove = document.createElement("button");
    remove.type = "button";
    remove.textContent = "Kunden löschen";
    remove.addEventListener("click", () => {
      if (!window.confirm("Diesen Kunden und seine vorhandenen Website-Aufträge löschen?")) return;
      remove.disabled = true;
      button.disabled = true;
      void api
        .deleteAdminCustomer({ customerId: customer.customer_id })
        .then(refresh)
        .catch(showError)
        .finally(() => {
          remove.disabled = false;
          button.disabled = false;
        });
    });
    const actions = document.createElement("div");
    actions.className = "customer-actions";
    actions.append(button, remove);
    row.insertCell().append(actions);
  }
  if (customer.category === "LIVE_PREPARING") cell(row, livePreparationStatus(customer.domain_status));
  if (customer.category === "LIVE") row.insertCell().append(actionLink("anzeigen", () => website(customer.slug)));
  const labels = customerColumns(customer.category);
  Array.from(row.cells).forEach((column, index) => (column.dataset.label = labels[index]));
}

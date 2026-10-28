import type { AdminCustomer } from "./generated/models/AdminCustomer";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { cell } from "../shared/elements";
import { customerApproval } from "./customer-approval";

export const customerCategories: Record<AdminCustomer["category"], string> = {
  EMAIL_APPROVED: "E-Mail zugestimmt",
  INVOICE_REQUESTED: "Rechnung angefordert",
  PAID_WAITING_APPROVAL: "Gezahlt – Warten auf Freigabe",
  PAID_IN_PROGRESS: "Gezahlt – in Bearbeitung",
  PAID_LIVE: "Gezahlt – live",
  NO_CONSENT: "Keine E-Mail-Zustimmung",
};

function link(parent: HTMLElement, url: string, text: string): void {
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.target = "_blank";
  anchor.rel = "noopener noreferrer";
  anchor.textContent = text;
  parent.append(anchor, document.createElement("br"));
}

export function customerRow(row: HTMLTableRowElement, customer: AdminCustomer, client: AdminCustomersApi, changed: () => Promise<void>): void {
  link(cell(row, ""), customer.customer_url, customer.customer_id);
  const billing = customer.billing;
  const address = billing ? `${billing.company_name}, ${billing.street}, ${billing.postal_code} ${billing.city}, ${billing.country_code}` : "";
  cell(row, [customer.contact_person, customer.email, customer.phone_number, address].filter(Boolean).join(" · "));
  const website = cell(row, customer.slug);
  website.append(document.createElement("br"));
  link(website, customer.preview_url, "Vorschau öffnen");
  if (customer.domain && customer.category === "PAID_LIVE") link(website, `https://${customer.domain}`, customer.domain);
  else if (customer.domain) website.append(document.createTextNode(customer.domain));
  const state = cell(row, customerCategories[customer.category]);
  state.append(document.createElement("br"), document.createTextNode(customer.domain_status ?? customer.invoice_status ?? ""));
  for (const kind of ["OFFER", "INVOICE"] as const) {
    const target = cell(row, "");
    const documents = customer.documents.filter((document) => document.kind === kind);
    if (!documents.length) target.textContent = "Kein versandtes PDF vorhanden";
    for (const document of documents) {
      const sent = new Date(document.sent_at).toLocaleString("de-DE", { timeZoneName: "short" });
      link(target, document.url, `${document.filename} · ${sent}`);
    }
  }
  customerApproval(row.insertCell(), customer, client, changed);
}

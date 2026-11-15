import { unchanged } from "../shared/live-view";
import type { PaymentsApi } from "./generated/apis/PaymentsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { MailApi } from "./generated/apis/MailApi";
import { cell, element, onAction } from "../shared/elements";
import { actionLink } from "./action-link";
import { customerDetails } from "./customer-details";
import { mailDetails } from "./mail-details";

type PaymentStatus = NonNullable<NonNullable<Parameters<PaymentsApi["listPayments"]>[0]>["status"]>;

export function paymentTable(client: PaymentsApi, customers: AdminCustomersApi, mail: MailApi): () => Promise<void> {
  let page = 1;
  let total = 0;
  let revision = 0;
  async function refresh(): Promise<void> {
    const requested = ++revision;
    const status = element<HTMLSelectElement>("#payment-status").value;
    const needsReview = element<HTMLSelectElement>("#payment-needs-review").value;
    const response = await client.listPayments({
      status: ["UNMATCHED", "MATCHED", "REFUND", "IGNORED"].find((value): value is PaymentStatus => value === status),
      needsReview: needsReview ? needsReview === "true" : undefined,
      page,
      pageSize: 25,
    });
    if (requested !== revision) return;
    total = response.total;
    if (page > 1 && (page - 1) * 25 >= total) {
      page = Math.max(1, Math.ceil(total / 25));
      await refresh();
      return;
    }
    const body = element<HTMLTableSectionElement>("#payments");
    if (unchanged(body, [page, response])) return;
    body.replaceChildren();
    for (const record of response.items) {
      const row = body.insertRow();
      row.id = `admin-payment-${record.id}`;
      const booking = new Date(record.booking_date).toLocaleDateString("de-DE", { timeZone: "UTC" });
      for (const value of [
        `${record.simulated ? "Testzahlung · " : ""}${record.id} · ${booking}`,
        `${record.amount.replace(".", ",")} ${record.currency}`,
        record.reference,
      ])
        cell(row, value);
      const identifier = record.customer_id;
      const delivery = record.invoice_delivery_id;
      if (identifier) row.insertCell().append(actionLink(identifier, () => customerDetails(customers, identifier)));
      else cell(row, "—");
      if (delivery) row.insertCell().append(actionLink("anzeigen", () => mailDetails(mail, delivery)));
      else cell(row, "Noch keine Rechnung versendet");
    }
    element("#payments-empty").hidden = total !== 0;
    element("#payment-page").textContent = `Seite ${page} · ${total} Buchungen`;
    element<HTMLButtonElement>("#payment-previous").disabled = page === 1;
    element<HTMLButtonElement>("#payment-next").disabled = page * 25 >= total;
  }
  onAction("#refresh-payments", refresh);
  onAction("#payment-filters", async () => {
    page = 1;
    await refresh();
  });
  onAction("#payment-previous", async () => {
    if (page > 1) page--;
    await refresh();
  });
  onAction("#payment-next", async () => {
    if (page * 25 < total) page++;
    await refresh();
  });
  return refresh;
}

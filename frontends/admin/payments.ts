import type { PaymentsApi } from "./generated/apis/PaymentsApi";
import type { PaymentRecord } from "./generated/models/PaymentRecord";
import { cell, element, onAction } from "../shared/elements";
import { paymentLabels } from "./payment-labels";

type PaymentStatus = NonNullable<NonNullable<Parameters<PaymentsApi["listPayments"]>[0]>["status"]>;

export function paymentTable(client: PaymentsApi, review: (record: PaymentRecord) => Promise<void>): () => Promise<void> {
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
    body.replaceChildren();
    for (const record of response.items) {
      const labels = paymentLabels(record);
      const row = body.insertRow();
      for (const value of [
        `${record.id} · ${new Date(record.booking_date).toLocaleDateString("de-DE", { timeZone: "UTC" })}`,
        `${record.amount.replace(".", ",")} ${record.currency}`,
        record.reference,
        labels.status,
        labels.invoice,
        labels.reason,
      ])
        cell(row, value);
      const action = document.createElement("button");
      action.type = "button";
      action.className = "secondary";
      action.id = `payment-review-${record.id}`;
      action.textContent = "Prüfen";
      row.insertCell().append(action);
      onAction(`#${action.id}`, () => review(record));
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

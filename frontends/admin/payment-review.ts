import type { PaymentsApi } from "./generated/apis/PaymentsApi";
import type { PaymentRecord } from "./generated/models/PaymentRecord";
import { element, onAction } from "../shared/elements";

export function paymentReview(client: PaymentsApi, changed: () => Promise<void>): (record: PaymentRecord) => Promise<void> {
  let selected: PaymentRecord | null = null;
  let revision = 0;
  async function open(record: PaymentRecord): Promise<void> {
    selected = record;
    const requested = ++revision;
    element("#payment-review").hidden = false;
    const date = new Date(record.booking_date).toLocaleDateString("de-DE", { timeZone: "UTC" });
    element("#payment-selected").textContent = `Buchung ${record.id} · ${date} · ${record.amount.replace(".", ",")} ${record.currency}`;
    element("#payment-reference").textContent = record.reference;
    element<HTMLInputElement>("#payment-invoice").value = record.invoice_reference ?? "";
    element<HTMLTextAreaElement>("#payment-reason").value = "";
    element<HTMLInputElement>("#payment-confirmed").checked = false;
    element("#payment-reviews").textContent = "Verlauf wird geladen …";
    const history = await client.listPaymentReviews({ paymentId: record.id }).catch((error: unknown) => {
      if (requested === revision) element("#payment-reviews").textContent = "Verlauf konnte nicht geladen werden.";
      throw error instanceof Error ? error : new Error("Verlauf konnte nicht geladen werden.");
    });
    if (requested !== revision) return;
    element("#payment-reviews").textContent = history.length
      ? history
          .map(
            (entry) =>
              `${new Date(entry.created_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" })} · ${entry.actor}\n` +
              `${entry.previous_invoice ?? "ohne Zuordnung"} → ${entry.invoice ?? "ausgeschlossen"}\n${entry.reason}`,
          )
          .join("\n\n")
      : "Keine manuellen Prüfungen vorhanden.";
  }
  onAction("#payment-assignment", async () => {
    if (!selected) throw new Error("Bitte zuerst eine Bankbuchung auswählen.");
    if (!element<HTMLInputElement>("#payment-confirmed").checked) throw new Error("Bitte die geprüfte Zuordnung ausdrücklich bestätigen.");
    const reason = element<HTMLTextAreaElement>("#payment-reason").value.trim();
    if (!reason) throw new Error("Bitte die Zuordnung begründen.");
    const requested = revision;
    const record = await client.assignPayment({
      paymentId: selected.id,
      paymentAssignmentRequest: {
        invoice_reference: element<HTMLInputElement>("#payment-invoice").value.trim().toUpperCase() || null,
        version: selected.version,
        confirmed: true,
        reason,
      },
    });
    const updates = [changed()];
    if (requested === revision) updates.push(open(record));
    const results = await Promise.allSettled(updates);
    if (results.some((result) => result.status === "rejected")) {
      throw new Error("Zuordnung wurde gespeichert. Bitte Daten aktualisieren; ein Teil der Anzeige konnte nicht geladen werden.");
    }
  });
  onAction("#payment-review-close", async () => {
    revision++;
    selected = null;
    element("#payment-review").hidden = true;
    await Promise.resolve();
  });
  return open;
}

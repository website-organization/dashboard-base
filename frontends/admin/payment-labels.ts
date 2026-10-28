import type { PaymentRecord } from "./generated/models/PaymentRecord";

const statuses: Record<PaymentRecord["status"], string> = {
  UNMATCHED: "Nicht zugeordnet",
  MATCHED: "Zugeordnet",
  REFUND: "Rückbuchung",
  IGNORED: "Ausgeschlossen",
};
const reasons: Record<string, string> = {
  WRONG_CURRENCY: "Währung passt nicht zur EUR-Rechnung.",
  ZERO_AMOUNT: "Buchung ohne Zahlungsbetrag.",
  AMBIGUOUS_REFERENCE: "Mehrere Rechnungsnummern gefunden.",
  NO_REFERENCE: "Keine eindeutige Rechnungsnummer gefunden.",
  UNKNOWN_INVOICE: "Rechnung noch nicht vorhanden.",
  INVALID_ORDER: "Bestätigten Auftrag prüfen.",
  NO_DOCUMENT: "Rechnung noch nicht erstellt.",
  INVALID_DOCUMENT: "Gespeicherte Rechnung prüfen.",
  BEFORE_INVOICE: "Buchung liegt vor der Rechnungserstellung.",
  MANUALLY_IGNORED: "Nach manueller Prüfung ausgeschlossen.",
};
const invoices: Record<string, string> = { OPEN: "offen", PARTIAL: "teilbezahlt", PAID: "bezahlt", REVERSED: "zurückgebucht" };

export function paymentLabels(record: PaymentRecord): { status: string; invoice: string; reason: string } {
  const notes = [];
  if (record.review_reason) notes.push(reasons[record.review_reason] ?? record.review_reason);
  if (record.status === "REFUND" && record.reverses_id === null) notes.push("Rückbuchung keiner einzelnen Einzahlung zugeordnet.");
  if (record.overpaid_amount !== "0.00") notes.push(`Überzahlung: ${record.overpaid_amount.replace(".", ",")} EUR`);
  return {
    status: statuses[record.status],
    invoice: record.invoice_reference ? `${record.invoice_reference} · ${invoices[record.invoice_status ?? ""] ?? "wird geprüft"}` : "—",
    reason: notes.join(" ") || "—",
  };
}

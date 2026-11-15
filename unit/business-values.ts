import { strict as assert } from "node:assert";
import { customerColumns, livePreparationStatus } from "../frontends/admin/customer-stages";
import { paymentLabels } from "../frontends/admin/payment-labels";
import type { PaymentRecord } from "../frontends/admin/generated/models/PaymentRecord";
import { example } from "./frontend";

function payment(changes: Partial<PaymentRecord> = {}): PaymentRecord {
  return {
    id: 1,
    simulated: false,
    version: 1,
    customer_id: null,
    invoice_delivery_id: null,
    amount: "150.00",
    currency: "EUR",
    reference: "own payment",
    booking_date: "2026-01-01",
    status: "UNMATCHED",
    review_reason: null,
    assignment_source: "NONE",
    needs_review: true,
    invoice_id: null,
    invoice_reference: null,
    invoice_status: null,
    invoice_received_amount: null,
    overpaid_amount: "0.00",
    reverses_id: null,
    created_at: "2026-01-01T12:00:00Z",
    ...changes,
  };
}

export async function paymentDescriptions(): Promise<void> {
  await example("Unzugeordnet ohne irreführende Rechnung oder Überzahlung", () => {
    assert.deepEqual(paymentLabels(payment()), { status: "Nicht zugeordnet", invoice: "—", reason: "—" });
  });
  for (const [status, label] of [
    ["OPEN", "offen"],
    ["PARTIAL", "teilbezahlt"],
    ["PAID", "bezahlt"],
    ["REVERSED", "zurückgebucht"],
  ]) {
    await example(`Rechnungszustand ${status}`, () => {
      const result = paymentLabels(payment({ invoice_reference: "SW-2026-0000001", invoice_status: status, status: "MATCHED" }));
      assert.equal(result.invoice, "SW-2026-0000001 · " + label);
      assert.equal(result.status, "Zugeordnet");
    });
  }
  await example("Rückbuchung, Überzahlung und Prüfgrund bleiben gleichzeitig sichtbar", () => {
    const result = paymentLabels(payment({ status: "REFUND", overpaid_amount: "10.25", review_reason: "AMBIGUOUS_REFERENCE" }));
    assert.equal(result.status, "Rückbuchung");
    assert.match(result.reason, /Mehrere Rechnungsnummern/);
    assert.match(result.reason, /keiner einzelnen Einzahlung/);
    assert.match(result.reason, /10,25 EUR/);
    assert.doesNotMatch(paymentLabels(payment({ status: "REFUND", reverses_id: 2 })).reason, /keiner einzelnen Einzahlung/);
  });
  await example("Ausgeschlossene Zahlung und unbekannter Prüfgrund verschwinden nicht", () => {
    assert.equal(paymentLabels(payment({ status: "IGNORED", review_reason: "OWN_NEW_REASON" })).reason, "OWN_NEW_REASON");
    assert.equal(paymentLabels(payment({ status: "IGNORED" })).status, "Ausgeschlossen");
    assert.match(paymentLabels(payment({ invoice_reference: "SW-2026-0000001", invoice_status: "NEW_STATE" })).invoice, /wird geprüft/);
  });
}

export async function customerStageRules(): Promise<void> {
  for (const category of ["DEMO_PREPARING", "DEMO_UPDATING"] as const) {
    await example(`Vorbereitungsphase ${category}`, () => {
      assert.deepEqual(customerColumns(category), ["Kontaktperson", "Link", "Bearbeitungsstand"]);
    });
  }
  await example("Vorbereitete Demo zeigt Healthcheck statt aktiver Bearbeitung", () => {
    assert.deepEqual(customerColumns("DEMO_REVIEW"), ["Kontaktperson", "Link", "Vorschau-Healthcheck"]);
  });
  for (const category of ["MAIL_SENT", "INVOICE_REQUESTED", "PAID_DNS_PENDING", "LIVE_PREPARING", "LIVE"] as const) {
    await example(`Kundenphase ${category} behält passende Felder`, () => {
      const columns = customerColumns(category);
      assert(columns.includes("Kunden-ID"));
      assert.equal(columns.includes("Telefonnummer"), category === "PAID_DNS_PENDING");
      assert.equal(columns.includes("Website"), category === "LIVE");
      assert.equal(columns.includes("Status der Liveseite"), category === "LIVE_PREPARING");
    });
  }
  await example("Ausstehende Freigabe, Fehler und unbekannter Zustand bleiben unterscheidbar", () => {
    assert.notEqual(livePreparationStatus("WAITING_PAYMENT"), livePreparationStatus("WAITING_DNS"));
    assert.match(livePreparationStatus("FAILED"), /fehlgeschlagen/);
    assert.equal(livePreparationStatus(null), "Domain noch nicht eingerichtet");
    assert.equal(livePreparationStatus("OWN_NEW_STATE"), "Liveseite wird vorbereitet");
  });
}

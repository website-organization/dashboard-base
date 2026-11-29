import type { AdminCustomer } from "./generated/models/AdminCustomer";

export const customerCategories: Record<AdminCustomer["category"], string> = {
  DEMO_REVIEW: "Demo vorbereitet – Wartet auf Admin",
  MAIL_SENT: "E-Mail an Kunden geschickt – Noch nicht bezahlt",
  INVOICE_REQUESTED: "Rechnung angefordert – Noch nicht bezahlt",
  PAID_DNS_PENDING: "Bezahlt – DNS noch nicht angepasst",
  LIVE_PREPARING: "Liveseite wird vorbereitet",
  LIVE: "Liveseite ist aktiv",
  DEMO_NOT_STARTED: "Demoerstellung noch nicht gestartet",
  DEMO_PREPARING: "Demo wird vorbereitet",
  DEMO_UPDATING: "Demo wird geupdatet",
};

export function livePreparationStatus(value: string | null): string {
  const labels: Record<string, string> = {
    NOT_REQUESTED: "Domain noch nicht eingerichtet",
    WAITING_PAYMENT: "Zahlung wird geprüft",
    WAITING_DNS: "DNS-Einträge fehlen noch",
    WAITING_PREVIEW: "Wartet auf die vom Kunden angenommene Vorschau",
    WAITING_CAPACITY: "Freier Hosting-Speicher wird zugewiesen",
    READY: "Freigeschaltetes Website-Paket wird vorbereitet",
    QUEUED: "Veröffentlichung ist eingereiht",
    WAITING_DEPLOYMENT: "Website wird auf dem Hosting-Server ausgerollt",
    VERIFYING: "HTTPS und ausgelieferte Version werden geprüft",
    LIVE: "Liveseite ist aktiv",
    FAILED: "Veröffentlichung fehlgeschlagen",
  };
  return labels[value ?? "NOT_REQUESTED"] ?? "Liveseite wird vorbereitet";
}

export function customerColumns(category: AdminCustomer["category"]): string[] {
  if (category === "DEMO_NOT_STARTED") return ["Kontaktperson", "Link", "Aktionen"];
  if (category === "DEMO_PREPARING" || category === "DEMO_UPDATING") return ["Kontaktperson", "Link", "Bearbeitungsstand"];
  if (category === "DEMO_REVIEW") return ["Kontaktperson", "Link", "Vorschau-Healthcheck"];
  return [
    "Kontaktperson",
    ...(category === "PAID_DNS_PENDING" ? ["Telefonnummer"] : []),
    "Kunden-ID",
    category === "MAIL_SENT" ? "E-Mail" : "E-Mails",
    "Link",
    ...(category === "LIVE_PREPARING" ? ["Status der Liveseite"] : category === "LIVE" ? ["Website"] : []),
  ];
}

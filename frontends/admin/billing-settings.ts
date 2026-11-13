import { liveSettings } from "../shared/live-settings";
import type { BillingSettingsApi } from "./generated/apis/BillingSettingsApi";
import type { BillingSettingsRecord } from "./generated/models/BillingSettingsRecord";
import { element, onAction } from "../shared/elements";

const fields = [
  ["company_name", "Name / Unternehmensname"],
  ["street_name", "Straße"],
  ["house_number", "Hausnummer"],
  ["postal_code", "Postleitzahl"],
  ["city", "Ort"],
  ["country_code", "Ländercode"],
  ["country_name", "Land"],
  ["email", "Kontakt-E-Mail"],
  ["tax_id", "Steuernummer / USt-IdNr."],
  ["iban", "IBAN"],
  ["bic", "BIC"],
  ["tax_rate", "Umsatzsteuersatz"],
  ["tax_exemption", "Steuerbefreiungshinweis"],
] as const;

export function billingSettings(client: BillingSettingsApi, changed: () => Promise<void>): () => Promise<void> {
  let version: number | null = null;
  const live = liveSettings(
    element<HTMLFormElement>("#billing-settings"),
    ["offer_settings", "billing_settings"],
    () => client.getBillingSettings(),
    show,
    element("#billing-save-result"),
  );
  function showTaxKind(): void {
    element("#billing-tax-kind").textContent = element<HTMLInputElement>("#billing-tax_included").checked
      ? "Inklusive: Die eingetragenen Angebotspreise sind Endpreise mit Umsatzsteuer."
      : "Zuzüglich: Die eingetragenen Angebotspreise sind Nettopreise; die Umsatzsteuer kommt hinzu.";
  }
  element("#billing-tax_included").addEventListener("change", showTaxKind);
  function show(settings: BillingSettingsRecord): void {
    if (!live.accept(settings)) return;
    version = settings.version;
    for (const [field] of fields) element<HTMLInputElement | HTMLTextAreaElement>(`#billing-${field}`).value = settings[field];
    element<HTMLInputElement>("#billing-tax_included").checked = settings.tax_included;
    showTaxKind();
    const updated = new Date(settings.updated_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" });
    element("#billing-version").textContent = `Fassung ${settings.version} · gespeichert am ${updated}`;
    element<HTMLFieldSetElement>("#billing-settings fieldset").disabled = false;
  }
  async function refresh(): Promise<void> {
    show(await client.getBillingSettings());
    element("#billing-save-result").textContent = "Gespeicherte Rechnungsstellerangaben geladen.";
  }
  onAction("#billing-reload", refresh);
  onAction("#billing-settings", async () => {
    element("#billing-save-result").textContent = "";
    if (version === null) throw new Error("Bitte zuerst die gespeicherten Rechnungsstellerangaben laden.");
    const value = (field: string): string => element<HTMLInputElement | HTMLTextAreaElement>(`#billing-${field}`).value;
    const settings = await client.updateBillingSettings({
      billingSettingsRequest: {
        version,
        company_name: value("company_name"),
        street_name: value("street_name"),
        house_number: value("house_number"),
        postal_code: value("postal_code"),
        city: value("city"),
        country_code: value("country_code"),
        country_name: value("country_name"),
        email: value("email"),
        tax_id: value("tax_id"),
        iban: value("iban"),
        bic: value("bic"),
        tax_rate: value("tax_rate"),
        tax_exemption: value("tax_exemption"),
        tax_included: element<HTMLInputElement>("#billing-tax_included").checked,
      },
    });
    show(settings);
    element("#billing-save-result").textContent = settings.ready
      ? "Rechnungssteller vollständig gespeichert. Bestehende Rechnungen bleiben unverändert."
      : "Entwurf gespeichert. Fehlende Angaben können Sie später ergänzen.";
    await changed();
  });
  return refresh;
}

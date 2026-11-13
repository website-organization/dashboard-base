import { liveSettings } from "../shared/live-settings";
import type { OfferSettingsApi } from "./generated/apis/OfferSettingsApi";
import type { OfferSettingsRecord } from "./generated/models/OfferSettingsRecord";
import { element, onAction } from "../shared/elements";

export function offerSettings(client: OfferSettingsApi): () => Promise<void> {
  let version: number | null = null;
  const live = liveSettings(
    element<HTMLFormElement>("#offer-settings"),
    ["offer_settings", "billing_settings"],
    () => client.getOfferSettings(),
    show,
    element("#offer-save-result"),
  );
  function show(settings: OfferSettingsRecord): void {
    if (!live.accept(settings)) return;
    version = settings.version;
    element<HTMLInputElement>("#offer-setup").value = settings.setup_amount;
    element<HTMLInputElement>("#offer-annual").value = settings.annual_amount;
    element<HTMLTextAreaElement>("#offer-scope").value = settings.service_scope;
    element<HTMLTextAreaElement>("#offer-duration").value = settings.duration;
    element<HTMLTextAreaElement>("#offer-payment").value = settings.payment_terms;
    element<HTMLTextAreaElement>("#offer-cancellation").value = settings.cancellation;
    const updated = new Date(settings.updated_at).toLocaleString("de-DE", { timeZone: "Europe/Berlin" });
    element("#offer-version").textContent =
      `Fassung ${settings.terms_version ?? "noch nicht vollständig"} · gespeichert am ${updated} · ` +
      `Gesamtbetrag im ersten Jahr: ${settings.invoice_amount?.replace(".", ",") ?? "noch nicht berechenbar"} EUR`;
    element("#offer-price-kind").textContent =
      settings.tax_rate === null
        ? "Bitte zuerst den Umsatzsteuersatz und gegebenenfalls den Befreiungshinweis beim Rechnungssteller einrichten."
        : `${settings.tax_included ? "Endpreise inklusive" : "Nettopreise zuzüglich"} ${settings.tax_rate.replace(".", ",")} % Umsatzsteuer.`;
    element("#offer-terms").textContent = settings.terms_text;
    element<HTMLFieldSetElement>("#offer-settings fieldset").disabled = false;
  }
  async function refresh(): Promise<void> {
    show(await client.getOfferSettings());
    element("#offer-save-result").textContent = "Gespeicherte Einstellungen geladen.";
  }
  onAction("#offer-reload", refresh);
  onAction("#offer-settings", async () => {
    element("#offer-save-result").textContent = "";
    if (version === null) throw new Error("Bitte zuerst die gespeicherten Einstellungen laden.");
    const settings = await client.updateOfferSettings({
      offerSettingsRequest: {
        version,
        setup_amount: element<HTMLInputElement>("#offer-setup").value,
        annual_amount: element<HTMLInputElement>("#offer-annual").value,
        service_scope: element<HTMLTextAreaElement>("#offer-scope").value,
        duration: element<HTMLTextAreaElement>("#offer-duration").value,
        payment_terms: element<HTMLTextAreaElement>("#offer-payment").value,
        cancellation: element<HTMLTextAreaElement>("#offer-cancellation").value,
      },
    });
    show(settings);
    element("#offer-save-result").textContent = "Einstellungen gespeichert. Bestehende Aufträge und Rechnungen bleiben unverändert.";
  });
  return refresh;
}

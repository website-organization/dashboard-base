export const billingLayout = `
<section aria-labelledby="billing-title"><h2 id="billing-title">Rechnungssteller einrichten</h2>
<p>Neue Rechnungen übernehmen diese Angaben als feste Kopie. Bereits erzeugte Rechnungen bleiben unverändert.</p>
<p>Unvollständige Angaben können als Entwurf gespeichert werden. Rechnungen werden erst mit vollständigen Angaben erzeugt.</p>
<form id="billing-settings" class="offer-settings"><fieldset disabled><legend>Adresse, Zahlung und Steuern</legend>
<div class="offer-prices"><label>Vor- und Nachname / vollständiger Unternehmensname
<input id="billing-company_name" type="text" maxlength="200" autocomplete="organization" /></label>
<label>Straße<input id="billing-street_name" type="text" maxlength="180" autocomplete="address-line1" /></label>
<label>Hausnummer<input id="billing-house_number" type="text" maxlength="19" /></label>
<label>Postleitzahl<input id="billing-postal_code" type="text" maxlength="20" autocomplete="postal-code" /></label>
<label>Ort<input id="billing-city" type="text" maxlength="120" autocomplete="address-level2" /></label>
<label>Ländercode, zum Beispiel DE<input id="billing-country_code" type="text" maxlength="2" pattern="[A-Z]{2}" /></label>
<label>Land<input id="billing-country_name" type="text" maxlength="100" autocomplete="country-name" /></label>
<label>Kontakt-E-Mail<input id="billing-email" type="email" maxlength="254" autocomplete="email" /></label>
<label>Steuernummer / USt-IdNr.<input id="billing-tax_id" type="text" maxlength="60" autocomplete="off" /></label>
<label>IBAN<input id="billing-iban" type="text" maxlength="34" autocomplete="off" /></label>
<label>BIC, optional<input id="billing-bic" type="text" maxlength="11" autocomplete="off" /></label>
<label>Umsatzsteuersatz in Prozent
<input id="billing-tax_rate" type="number" min="0" max="100" step="0.01" aria-describedby="billing-tax-help" /></label></div>
<label class="actions tax-toggle"><input id="billing-tax_included" type="checkbox" role="switch" />
<span>Umsatzsteuer in den eingetragenen Preisen enthalten</span></label>
<p id="billing-tax-kind"></p>
<label>Steuerbefreiung / Kleinunternehmerhinweis
<textarea id="billing-tax_exemption" rows="3" maxlength="500" aria-describedby="billing-tax-help"></textarea></label>
<p id="billing-tax-help">Bei 0 % ist ein zutreffender Befreiungshinweis erforderlich. Eine leere Steuerangabe bleibt unvollständig.</p>
<div class="actions"><button type="submit">Rechnungssteller speichern</button>
<button id="billing-reload" class="secondary" type="button">Gespeicherte Angaben laden</button></div>
</fieldset></form><p id="billing-save-result" role="status" aria-live="polite"></p><p id="billing-version"></p></section>`;

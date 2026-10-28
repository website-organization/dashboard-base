export const offerLayout = `
<section aria-labelledby="offer-title"><h2 id="offer-title">Angebot einrichten</h2>
<p>Diese Preise und Bedingungen gelten für neue Bestellungen und Vorschau-Mails.
Bereits bestätigte Aufträge und Rechnungen behalten ihre damaligen Konditionen.</p>
<form id="offer-settings" class="offer-settings"><fieldset disabled><legend>Preise und Vertragsbedingungen</legend>
<p id="offer-price-kind"></p><div class="offer-prices"><label>Preis einmalige Einrichtung (EUR)
<input id="offer-setup" type="number" min="0" max="9999999.99" step="0.01" required /></label>
<label>Preis pro Jahr (EUR)
<input id="offer-annual" type="number" min="0" max="9999999.99" step="0.01" required /></label></div>
<label>Leistungsumfang<textarea id="offer-scope" rows="5" maxlength="4000" required></textarea></label>
<label>Laufzeit<textarea id="offer-duration" rows="3" maxlength="4000" required></textarea></label>
<label>Zahlungsbedingungen<textarea id="offer-payment" rows="5" maxlength="4000" required></textarea></label>
<label>Kündigung<textarea id="offer-cancellation" rows="5" maxlength="4000" required></textarea></label>
<div class="actions"><button type="submit">Einstellungen speichern</button>
<button id="offer-reload" class="secondary" type="button">Gespeicherte Werte laden</button></div>
</fieldset></form><p id="offer-save-result" role="status" aria-live="polite"></p><p id="offer-version"></p>
<details><summary>Aktuelle Angebots- und Vertragsfassung ansehen</summary><pre id="offer-terms"></pre></details></section>`;

export const paymentLayout = `
<section><header><h2>Zahlungsabgleich</h2>
<button id="refresh-payments" class="secondary" type="button">Aktualisieren</button></header>
<p>Buchungen mit einer eindeutigen bekannten Rechnungsnummer. Teilzahlungen und Rückbuchungen zählen zum Zahlungsstand.</p>
<form id="payment-filters"><label>Status<select id="payment-status"><option value="">Alle</option>
<option value="UNMATCHED">Nicht zugeordnet</option><option value="MATCHED">Zugeordnet</option>
<option value="REFUND">Rückbuchung</option><option value="IGNORED">Ausgeschlossen</option></select></label>
<label>Prüfung<select id="payment-needs-review"><option value="">Alle Buchungen</option><option value="true">Klärungsfälle</option>
<option value="false">Ohne Klärungsbedarf</option></select></label><button type="submit">Anwenden</button></form>
<div class="actions"><button id="payment-previous" class="secondary" type="button">Zurück</button><span id="payment-page"></span>
<button id="payment-next" class="secondary" type="button">Weiter</button></div><p id="payments-empty" hidden>Keine passenden Buchungen.</p>
<div class="table-scroll"><table><caption class="eyebrow">Bankbuchungen und Zuordnung</caption><thead><tr>
<th scope="col">Buchung</th><th scope="col">Betrag</th><th scope="col">Verwendungszweck</th><th scope="col">Zuordnung</th>
<th scope="col">Rechnung</th></tr></thead><tbody id="payments"></tbody></table></div></section>`;

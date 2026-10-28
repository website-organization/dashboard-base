export const paymentLayout = `
<section><header><h2>Zahlungsabgleich</h2>
<button id="refresh-payments" class="secondary" type="button">Aktualisieren</button></header>
<p>Gebuchte Kontobewegungen werden anhand der Rechnungsnummer zugeordnet. Teilzahlungen und Rückbuchungen zählen zum Zahlungsstand.</p>
<form id="payment-filters"><label>Status<select id="payment-status"><option value="">Alle</option>
<option value="UNMATCHED">Nicht zugeordnet</option><option value="MATCHED">Zugeordnet</option>
<option value="REFUND">Rückbuchung</option><option value="IGNORED">Ausgeschlossen</option></select></label>
<label>Prüfung<select id="payment-needs-review"><option value="true">Klärungsfälle</option><option value="">Alle Buchungen</option>
<option value="false">Ohne Klärungsbedarf</option></select></label><button type="submit">Anwenden</button></form>
<div class="actions"><button id="payment-previous" class="secondary" type="button">Zurück</button><span id="payment-page"></span>
<button id="payment-next" class="secondary" type="button">Weiter</button></div><p id="payments-empty" hidden>Keine passenden Buchungen.</p>
<div class="table-scroll"><table><caption class="eyebrow">Bankbuchungen und Zuordnung</caption><thead><tr>
<th scope="col">Buchung</th><th scope="col">Betrag</th><th scope="col">Verwendungszweck</th><th scope="col">Zuordnung</th>
<th scope="col">Rechnung</th><th scope="col">Klärung</th><th scope="col">Aktion</th></tr></thead><tbody id="payments"></tbody></table></div>
<div id="payment-review" hidden><h3>Bankbuchung prüfen</h3><p id="payment-selected"></p><pre id="payment-reference"></pre>
<form id="payment-assignment"><label>Rechnungsnummer<input id="payment-invoice" type="text" maxlength="40"
pattern="[Ss][Ww]-[0-9]{4}-[0-9]{7,}" placeholder="SW-2026-0000001" /></label>
<p>Mit einer Rechnungsnummer wird diese Buchung zugeordnet. Ein leeres Feld entfernt die Zuordnung und schließt die Buchung aus.</p>
<label>Begründung<textarea id="payment-reason" required maxlength="1000"></textarea></label>
<label><input id="payment-confirmed" type="checkbox" required /> Ich habe die Bankbuchung und die gewünschte Zuordnung geprüft.</label>
<button type="submit">Geprüfte Zuordnung speichern</button></form>
<p>Dies aktualisiert Zahlungsstand und Provision. Eine ausgehende Überweisung wird dadurch nicht ausgelöst.</p>
<h3>Letzte 50 manuellen Prüfungen</h3><pre id="payment-reviews"></pre>
<button id="payment-review-close" class="secondary" type="button">Schließen</button></div></section>`;

export const customerLayout = `
<section><header><h2>Kunden</h2><button id="refresh-customers" class="secondary" type="button">Aktualisieren</button></header>
<form id="customer-filters"><label>Suchen<input id="customer-search" type="search" maxlength="200" placeholder="ID, Kontakt oder Domain" /></label>
<label>Bearbeitungsstand<select id="customer-category"><option value="">Alle</option>
<option value="EMAIL_APPROVED">E-Mail zugestimmt</option><option value="INVOICE_REQUESTED">Rechnung angefordert</option>
<option value="PAID_WAITING_APPROVAL">Gezahlt – Warten auf Freigabe</option><option value="PAID_IN_PROGRESS">Gezahlt – in Bearbeitung</option>
<option value="PAID_LIVE">Gezahlt – live</option><option value="NO_CONSENT">Keine E-Mail-Zustimmung</option></select></label>
<label>Zeilen je Seite<select id="customer-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form><p id="customer-empty" hidden>Keine passenden Kunden.</p>
<div class="table-scroll"><table><caption class="eyebrow">Kunden, Bearbeitungsstand und versandte Dokumente</caption><thead><tr>
<th scope="col">Kunden-ID</th><th scope="col">Stammdaten</th><th scope="col">Website</th><th scope="col">Bearbeitungsstand</th>
<th scope="col">Versandtes Angebot</th><th scope="col">Versandte Rechnung</th><th scope="col">Freigabe</th>
</tr></thead><tbody id="customers"></tbody></table></div><div class="actions">
<button id="customer-previous" class="secondary" type="button">Zurück</button><span id="customer-page" aria-live="polite"></span>
<button id="customer-next" class="secondary" type="button">Weiter</button></div></section>`;

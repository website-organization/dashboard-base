import { websiteLayout } from "./website-layout";
import { approvalLayout } from "./approval-layout";
import { mailLayout } from "./mail-layout";
import { paymentLayout } from "./payment-layout";
import { offerLayout } from "./offer-layout";
import { billingLayout } from "./billing-layout";
import { hostingLayout } from "./hosting-layout";

export const layout = `
<header><div><p class="eyebrow">Secret Webdesign · Administration</p><h1>Aus Kontakten werden Projekte.</h1></div>
<button id="logout" class="secondary" type="button">Abmelden</button></header><p id="notice" aria-live="polite"></p>
${websiteLayout}${offerLayout}${billingLayout}${hostingLayout}
<section><h2>Website prüfen und freigeben</h2><p>Vorschau mit der zugeordneten Kunden-ID öffnen und die Desktop-/Mobilprüfung durchführen.</p>
<form id="review-request"><label>Website-Slug<input id="review-slug" type="text" required maxlength="80" pattern="[a-z0-9]+(-[a-z0-9]+)*" />
</label>
<button type="submit">Website zur Prüfung auswählen</button></form><div id="review-details" hidden>
<p><a id="review-url" href="#review-request" target="_blank" rel="noopener noreferrer">Website öffnen</a></p>
<label>Kunden-ID / Vorschaupasswort<input id="review-password" type="password" readonly autocomplete="off" /></label>
<div class="actions"><button id="review-reveal" class="secondary" type="button">Passwort anzeigen</button>
<button id="review-copy" class="secondary" type="button">Passwort kopieren</button></div><p id="review-expiry"></p>
<button id="review-health" class="secondary" type="button">Healthcheck durchführen</button>
<p id="review-health-result" aria-live="polite"></p>
<p>Die Kundenfreigabe erfolgt erst nach den bestätigten Desktop- und Mobilprüfungen.</p>${approvalLayout}</div></section>
<section><header><h2>Targets</h2><button id="refresh-targets" class="secondary" type="button">Daten aktualisieren</button></header>
<form id="filters"><label>Target-ID<input id="target-id" type="number" min="1" step="1" /></label>
<label>Suchen<input id="search" type="search" placeholder="Kontakt, Freelancer oder Status" /></label>
<label>Freelancer<select id="freelancer-filter"><option value="">Alle</option></select></label>
<label>Anrufstatus<select id="telephone-status"><option value="">Alle</option>
<option>NOT_CALLED</option><option>EMAIL_APPROVED</option><option>REJECTED</option><option>UNREACHABLE</option><option>NOT_SUITABLE</option>
</select></label><label>E-Mail-Freigabe<select id="approved"><option value="">Alle</option>
<option value="true">Ja</option><option value="false">Nein</option></select></label>
<label>Rechnung<select id="invoice"><option value="">Alle</option><option>OPEN</option><option>PARTIAL</option>
<option>PAID</option><option>REVERSED</option></select></label>
<label>Zahlung<select id="paid"><option value="">Alle</option><option value="true">Bezahlt</option><option value="false">Nicht bezahlt</option>
</select></label><label>Live<select id="live"><option value="">Alle</option><option value="true">Ja</option><option value="false">Nein</option>
</select></label><label>Sortierung<select id="sort"></select></label>
<label>Richtung<select id="direction"><option value="asc">Aufsteigend</option><option value="desc">Absteigend</option></select></label>
<button type="submit">Anwenden</button></form>
<div class="actions"><button id="previous" class="secondary" type="button">Zurück</button><span id="page"></span>
<button id="next" class="secondary" type="button">Weiter</button></div>
<p id="targets-empty" hidden>Keine passenden Kontakte.</p>
<div class="table-scroll"><table><caption class="eyebrow">Kontakte und Bearbeitungsstand</caption><thead><tr>
<th scope="col">ID</th><th scope="col">URL</th><th scope="col">contact person</th><th scope="col">email</th><th scope="col">phone number</th>
<th scope="col">Freelancer</th><th scope="col">Anrufstatus</th><th scope="col">Freigabe</th><th scope="col">Rechnung</th>
<th scope="col">Bezahlt</th><th scope="col">Live</th></tr></thead><tbody id="targets"></tbody></table></div></section>
<section><h2>Targets importieren</h2><p>CSV mit den Spalten url, contact person, email und phone number.</p>
<form id="upload"><label>CSV-Datei<input id="csv" type="file" accept=".csv,text/csv" required /></label>
<button type="submit">Import bestätigen</button></form><p id="import-result" aria-live="polite"></p></section>
<section><header><h2>Freelancer</h2><div class="actions"><button id="refresh-freelancers" class="secondary" type="button">Aktualisieren</button>
<button id="create-freelancer" type="button">Freelancer anlegen</button></div></header>
<div class="table-scroll"><table><caption class="eyebrow">Zugänge und Fortschritt</caption><thead><tr><th scope="col">Nutzername</th>
<th scope="col">Festes Passwort</th><th scope="col">Zugewiesen</th><th scope="col">Bearbeitet</th><th scope="col">Kontaktiert</th>
<th scope="col">Bestätigt</th><th scope="col">Zahlend</th><th scope="col">Provision</th></tr></thead><tbody id="freelancers"></tbody>
</table></div></section>
${paymentLayout}${mailLayout}<section><header><h2>Aufträge</h2>
<button id="refresh-jobs" class="secondary" type="button">Aktualisieren</button></header>
<div class="table-scroll"><table><caption class="eyebrow">Verarbeitung und Fehler</caption><thead><tr><th scope="col">ID</th>
<th scope="col">Art</th><th scope="col">Status</th><th scope="col">Versuche</th><th scope="col">Fehler</th><th scope="col">Aktionen</th>
</tr></thead><tbody id="jobs"></tbody></table></div><pre id="job-log" aria-live="polite"></pre></section>`;

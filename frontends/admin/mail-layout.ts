export const mailLayout = `
<section><header><h2>E-Mail-Versand</h2><button id="refresh-mail" class="secondary" type="button">Aktualisieren</button></header>
<form id="mail-filters"><label>Kunden-ID<input id="mail-customer" type="search" maxlength="10" /></label>
<label>Status<select id="mail-status"><option value="">Alle</option><option value="PREPARED">Vorbereitet</option>
<option value="SENDING">Wird gesendet</option><option value="SENT">Versand bestätigt</option><option value="UNCERTAIN">Versandstatus unklar</option>
</select></label><button type="submit">Anwenden</button></form>
<p id="mail-empty" hidden>Noch keine passenden Nachrichten.</p>
<div class="table-scroll"><table><caption class="eyebrow">Nachrichten an Kunden</caption><thead><tr><th scope="col">Kunden-ID</th>
<th scope="col">Art der Nachricht</th><th scope="col">Empfänger</th><th scope="col">Zeitpunkt</th>
<th scope="col">Nachrichtenkennung</th></tr></thead><tbody id="mail-deliveries"></tbody></table></div>
<div class="actions"><button id="mail-previous" class="secondary" type="button">Zurück</button><span id="mail-page" aria-live="polite"></span>
<button id="mail-next" class="secondary" type="button">Weiter</button></div>${mailRecoveryLayout}</section>`;
import { mailRecoveryLayout } from "./mail-recovery-layout";

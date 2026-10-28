import { mailRecoveryLayout } from "./mail-recovery-layout";

export const mailLayout = `
<section><header><h2>E-Mail-Versand</h2><button id="refresh-mail" class="secondary" type="button">Aktualisieren</button></header>
<form id="mail-filters"><label>Status<select id="mail-status"><option value="">Alle</option><option value="PREPARED">Vorbereitet</option>
<option value="SENDING">Wird gesendet</option><option value="SENT">Versand bestätigt</option><option value="UNCERTAIN">Versandstatus unklar</option>
</select></label><button type="submit">Anwenden</button></form>
<p>Bei unklarem Versandstatus wird vor einem weiteren Sendeversuch das Postfach geprüft.</p>
<p id="mail-empty" hidden>Noch keine passenden Nachrichten.</p>
<div class="table-scroll"><table><caption class="eyebrow">Vorschauangebote und Rechnungen</caption><thead><tr><th scope="col">ID / Kunde</th>
<th scope="col">Nachricht</th><th scope="col">Empfänger</th><th scope="col">Status</th><th scope="col">Zeitpunkt</th>
<th scope="col">Nachrichtenkennung</th><th scope="col">Aktion</th></tr></thead><tbody id="mail-deliveries"></tbody></table></div>
<div class="actions"><button id="mail-previous" class="secondary" type="button">Zurück</button><span id="mail-page" aria-live="polite"></span>
<button id="mail-next" class="secondary" type="button">Weiter</button></div>${mailRecoveryLayout}</section>`;

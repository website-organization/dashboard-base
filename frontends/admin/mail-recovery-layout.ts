export const mailRecoveryLayout = `
<section id="mail-recovery" hidden aria-labelledby="mail-recovery-title"><header><h3 id="mail-recovery-title">Versandstatus klären</h3>
<button id="mail-recovery-close" class="secondary" type="button">Schließen</button></header>
<p id="mail-recovery-state" aria-live="polite"></p><dl><dt>Postfach</dt><dd id="mail-recovery-sender"></dd>
<dt>Empfänger</dt><dd id="mail-recovery-recipient"></dd><dt>Nachrichtenkennung</dt><dd id="mail-recovery-message"></dd>
<dt>Letzter Abgleich</dt><dd id="mail-recovery-checked"></dd></dl>
<div class="actions"><a id="mail-recovery-gmail" href="#mail-recovery" target="_blank" rel="noopener noreferrer">In Gmail prüfen</a>
<button id="mail-recovery-check" class="secondary" type="button">Erneut abgleichen</button></div>
<form id="mail-recovery-resume" hidden><label><input id="mail-confirm-unsent" type="checkbox" required />
Ich habe Empfänger, Betreff, Inhalt und Versandzeitpunkt in Gmail geprüft und bestätigt, dass diese E-Mail nicht gesendet wurde.</label>
<p id="mail-recovery-expiry"></p><p>Die Bestätigung gibt den vorhandenen Versandauftrag erneut zur Verarbeitung frei.</p>
<button id="mail-recovery-submit" type="submit">Versand erneut freigeben</button></form></section>`;

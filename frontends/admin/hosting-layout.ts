export const hostingLayout = `
<section aria-labelledby="hosting-title"><header><h2 id="hosting-title">Kundenhosting · Kapazitätsplanung</h2>
<div class="actions"><button id="hosting-refresh" type="button" class="secondary">Messwerte aktualisieren</button>
<button id="hosting-new" type="button">Server hinzufügen</button></div></header>
<section class="hosting-overview" aria-labelledby="hosting-overview-title"><h3 id="hosting-overview-title">Gesamtbewertung</h3>
<p id="hosting-overview" role="status" aria-live="polite">Messwerte werden geladen.</p><p id="hosting-count"></p></section>
<p>Nur produktive Kundenwebsites werden automatisch zugeteilt. Bestehende Websites und ihre Updates bleiben auf ihrem Server.</p>
<details class="hosting-policy"><summary>Messbasis, Reserven und Kaufempfehlung</summary><p id="hosting-policy"></p>
<p>Speicherreserven berücksichtigen Betrieb, neue Releases und alle ausstehenden Reservierungen. Ein zusammenhängender Tagestrend
wird über drei Tage vorausgedacht; ohne Tageshistorie wird kein Wachstum erfunden.
CPU-, RAM-, Netzwerk- und Antwortzeitwerte werden getrennt bewertet.</p>
<p>Ein einzelner voller Server ist bei freier geeigneter Gesamtkapazität kein Kaufgrund. Technische Störungen und fehlende Messwerte lösen
keine Kaufmail aus. Es werden keine Server automatisch bestellt und keine scheinbar exakten verbleibenden Website-Anzahlen berechnet.</p></details>
<div id="hosting-servers" class="hosting-servers"></div>
<details class="hosting-preview"><summary>Vorschauen · separat auf 31.70.152.194</summary><p id="hosting-preview"></p>
<p>Dieser Dashboard-Server zählt weder zur produktiven Hostingkapazität noch zur Kaufempfehlung.</p></details>
<form id="hosting-settings" class="offer-settings" hidden><fieldset><legend id="hosting-editor-title">Server hinzufügen</legend>
<div class="offer-prices"><label>Öffentliche IPv4-Adresse
<input id="hosting-ipv4" type="text" required maxlength="15" autocomplete="off" /></label>
<label>Anbindungsobergrenze in Mbit/s, falls belegt<input id="hosting-bandwidth" type="number" min="0.000001" step="any" /></label>
<label>Quelle der vertraglichen oder physischen Obergrenze<input id="hosting-source" type="text" maxlength="253" /></label></div>
<label class="actions"><input id="hosting-active" type="checkbox" />Für neue Websites freigeben</label>
<p>Die Anbindungsangabe ist eine belegte technische Referenz, keine frei gewählte Website-Grenze und keine Durchsatzgarantie.</p>
<p>Eine IP allein genügt nicht: Neue Server bleiben bis zur Einrichtung und einer ausreichenden gesunden Messreihe gesperrt.
Eine Aufnahmesperre beendet keine vorhandenen Websites oder deren Updates.</p>
<div class="actions"><button type="submit">Hosting-Server speichern</button>
<button id="hosting-cancel" type="button" class="secondary">Schließen</button></div></fieldset></form>
<p id="hosting-result" role="status" aria-live="polite"></p></section>`;

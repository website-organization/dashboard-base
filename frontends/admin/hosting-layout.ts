export const hostingLayout = `
<section aria-labelledby="hosting-title"><header><h2 id="hosting-title">Hosting-Server</h2>
<div class="actions"><button id="hosting-refresh" type="button" class="secondary">Messwerte aktualisieren</button>
<button id="hosting-new" type="button">Server hinzufügen</button></div></header>
<p>Vorschauen bleiben auf dem Dashboard. Neue Kundenwebsites erhalten einen passenden Hosting-Server; Updates bleiben dort.</p>
<div class="table-scroll"><table><caption>Konfigurierte Grenzen, reale Messungen und reservierte Kapazität</caption>
<thead><tr><th scope="col">Server / Aufgabe</th><th scope="col">IPv4</th><th scope="col">Zustand / Messzeitpunkt</th>
<th scope="col">Speichergrenze</th><th scope="col">Datenträger belegt / gesamt / frei</th>
<th scope="col">Websites / Limit</th><th scope="col">Reserviert</th><th scope="col">Netzwerk empfangen / gesendet</th>
<th scope="col">Aktion</th></tr></thead><tbody id="hosting-servers"></tbody></table></div>
<form id="hosting-settings" class="offer-settings" hidden><fieldset><legend id="hosting-editor-title">Server hinzufügen</legend>
<div class="offer-prices"><label>Öffentliche IPv4-Adresse
<input id="hosting-ipv4" type="text" required maxlength="15" autocomplete="off" /></label>
<label>Speichergrenze in GiB<input id="hosting-disk" type="number" required min="0.0009765625" step="any" /></label>
<label>Maximale Anzahl Websites<input id="hosting-sites" type="number" required min="1" max="10000" step="1" /></label></div>
<label class="actions"><input id="hosting-active" type="checkbox" />Server aktiv</label>
<p>Server ohne aktuelle Messwerte erhalten keine neuen Veröffentlichungen. Speicherwerte enthalten auch andere Dateien auf demselben Datenträger.</p>
<div class="actions"><button type="submit">Hosting-Server speichern</button>
<button id="hosting-cancel" type="button" class="secondary">Schließen</button></div></fieldset></form>
<p id="hosting-result" role="status" aria-live="polite"></p></section>`;

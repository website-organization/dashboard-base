export const websiteLayout = `
<section><details id="website-collapse" open><summary>Websites ein-/ausklappen</summary>
<header><h2>Websites</h2><button id="refresh-websites" class="secondary" type="button">Aktualisieren</button></header>
<form id="website-filters"><label>Suchen<input id="website-search" type="search" maxlength="200" placeholder="Name, Slug oder Domain" /></label>
<label>Art<select id="website-mode"><option value="">Alle</option><option value="DEMO">Demo</option><option value="PREVIEW">Preview</option>
<option value="LIVE">Live</option><option value="UNPUBLISHED">Nicht veröffentlicht</option></select></label>
<label>Veröffentlichung<select id="website-status"><option value="">Alle</option><option value="PUBLISHED">Veröffentlicht</option>
<option value="READY">Freigegeben</option><option value="REVIEW_PENDING">Prüfung offen</option>
<option value="PUBLICATION_PENDING">Veröffentlichung ausstehend</option><option value="BUILD_PENDING">Erstellung läuft</option>
<option value="FAILED">Fehlgeschlagen</option><option value="NOT_PUBLISHED">Nicht veröffentlicht</option><option value="LIVE">Live</option>
<option value="EXPIRED">Demo abgelaufen</option><option value="RETIRED">Demo entfernt</option>
</select></label><label>Sortierung<select id="website-sort"><option value="live_published_at">Neueste Liveschaltung</option>
<option value="published_at">Artefakt veröffentlicht am</option>
<option value="slug">Slug</option><option value="name">Name</option><option value="mode">Art</option>
<option value="publication_status">Veröffentlichung</option><option value="health_status">Healthcheck-Ergebnis</option>
<option value="health_checked_at">Zuletzt geprüft</option></select></label>
<label>Richtung<select id="website-direction"><option value="desc">Absteigend</option><option value="asc">Aufsteigend</option></select></label>
<label>Zeilen je Seite<select id="website-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form><p id="website-empty" hidden>Keine passenden Websites vorhanden.</p>
<div class="table-scroll"><table><caption class="eyebrow">Demo-, Preview- und Live-Websites</caption><thead><tr>
<th scope="col">Website</th><th scope="col">Status</th><th scope="col">Vorschau</th><th scope="col">Produktivdomain</th>
<th scope="col">Kunde</th><th scope="col">Demo-Hostingfrist</th><th scope="col">Hosting-Server</th><th scope="col">Letzte Veröffentlichung</th>
<th scope="col">Erfolgreiche Liveschaltung</th><th scope="col">Healthcheck</th><th scope="col">Aktionen</th>
</tr></thead><tbody id="websites"></tbody></table></div><div class="actions">
<button id="website-previous" class="secondary" type="button">Zurück</button><span id="website-page" aria-live="polite"></span>
<button id="website-next" class="secondary" type="button">Weiter</button></div></details></section>`;

import { sectionLayout } from "./section-navigation";

const listing = `<section id="website-list"><header><h2 id="website-section-title">Websites</h2>
<button id="refresh-websites" class="secondary" type="button">Aktualisieren</button></header>
<form id="website-filters"><label>Suchen<input id="website-search" type="search" maxlength="200" placeholder="URL, Kontakt oder Domain" /></label>
<label>Sortierung<select id="website-sort"><option value="name">Kontaktperson</option><option value="slug">Website</option>
<option value="published_at">Veröffentlichung</option><option value="health_status">Healthcheck-Ergebnis</option>
<option value="health_checked_at">Zuletzt geprüft</option></select></label>
<label>Richtung<select id="website-direction"><option value="asc">Aufsteigend</option><option value="desc">Absteigend</option></select></label>
<label>Zeilen je Seite<select id="website-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form><p id="website-empty" hidden>Keine passenden Websites vorhanden.</p>
<div class="table-scroll website-scroll" tabindex="0" role="region" aria-label="Website-Tabelle, horizontal scrollbar">
<table class="website-table"><caption id="website-caption" class="eyebrow">Aktuell verfügbare Websites</caption><thead><tr>
<th scope="col">URL</th><th scope="col">Link</th><th scope="col">Kunde</th><th scope="col">Frist</th>
<th scope="col">Hostingserver</th><th scope="col">Healthcheck</th><th scope="col">Details</th></tr></thead>
<tbody id="websites"></tbody></table></div><div class="actions">
<button id="website-previous" class="secondary" type="button">Zurück</button><span id="website-page" aria-live="polite"></span>
<button id="website-next" class="secondary" type="button">Weiter</button></div></section>`;

export const websitePanels = [
  { id: "preview", label: "Vorschauwebsites", content: listing },
  { id: "live", label: "Livewebsites", content: "" },
];
export const websiteLayout = sectionLayout("websites", "Website-Bereiche", websitePanels);

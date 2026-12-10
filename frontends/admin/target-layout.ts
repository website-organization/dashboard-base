import { sectionLayout } from "./section-navigation";

const listing = `
<section id="lead-list"><header><h2 id="lead-section-title">Leads</h2>
<button id="refresh-targets" class="secondary" type="button">Daten aktualisieren</button></header>
<form id="filters"><label>Lead-ID<input id="target-id" type="number" min="1" step="1" /></label>
<label>Suchen<input id="search" type="search" placeholder="Kontakt, Freelancer oder Status" /></label>
<label>Freelancer<select id="freelancer-filter"><option value="">Alle</option></select></label>
<label>Anrufstatus<select id="telephone-status"><option value="">Alle</option>
<option>NOT_CALLED</option><option>DEFERRED</option>
<option>EMAIL_APPROVED</option><option>REJECTED</option><option>UNREACHABLE</option><option>NOT_SUITABLE</option>
</select></label>
<label>Rechnung<select id="invoice"><option value="">Alle</option><option>OPEN</option><option>PARTIAL</option>
<option>PAID</option><option>REVERSED</option></select></label>
<label>Zahlung<select id="paid"><option value="">Alle</option><option value="true">Bezahlt</option><option value="false">Nicht bezahlt</option>
</select></label><label>Live<select id="live"><option value="">Alle</option><option value="true">Ja</option><option value="false">Nein</option>
</select></label><label>Sortierung<select id="sort"></select></label>
<label>Richtung<select id="direction"><option value="asc">Aufsteigend</option><option value="desc">Absteigend</option></select></label>
<label>Zeilen je Seite<select id="target-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form>
<div class="actions"><button id="previous" class="secondary" type="button">Zurück</button><span id="page"></span>
<button id="next" class="secondary" type="button">Weiter</button></div>
<p id="targets-empty" hidden>Keine passenden Leads.</p>
<div class="table-scroll"><table><caption class="eyebrow">Leads und Bearbeitungsstand</caption>
<thead><tr id="lead-columns"></tr></thead><tbody id="targets"></tbody></table></div></section>`;

const importing = `<section><h2>Leads importieren</h2><p>CSV mit den Spalten url, contact person, email und phone number.</p>
<form id="upload"><label>CSV-Datei<input id="csv" type="file" accept=".csv,text/csv" required /></label>
<button type="submit">Import bestätigen</button></form><p id="import-result" class="import-toast" role="status" hidden></p></section>`;

export const leadPanels = [
  { id: "UNASSIGNED", label: "Nicht zugewiesene Leads", content: listing },
  { id: "ASSIGNED", label: "Bereits zugewiesene Leads", content: "" },
  { id: "PROCESSED", label: "Bearbeitete Leads", content: "" },
  { id: "import", label: "CSV-Import", content: importing },
];

export const targetLayout = sectionLayout("leads", "Lead-Bereiche", leadPanels);

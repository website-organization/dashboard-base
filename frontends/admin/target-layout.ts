export const targetLayout = `
<section><details id="targets-collapse" open>
<summary>Targets ein-/ausklappen</summary><header><h2>Targets</h2>
<button id="refresh-targets" class="secondary" type="button">Daten aktualisieren</button></header>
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
<label>Zeilen je Seite<select id="target-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form>
<div class="actions"><button id="previous" class="secondary" type="button">Zurück</button><span id="page"></span>
<button id="next" class="secondary" type="button">Weiter</button></div>
<p id="targets-empty" hidden>Keine passenden Kontakte.</p>
<div class="table-scroll"><table><caption class="eyebrow">Kontakte und Bearbeitungsstand</caption><thead><tr>
<th scope="col">ID</th><th scope="col">URL</th><th scope="col">contact person</th><th scope="col">email</th><th scope="col">phone number</th>
<th scope="col">Freelancer</th><th scope="col">Anrufstatus</th><th scope="col">Freigabe</th><th scope="col">Rechnung</th>
<th scope="col">Bezahlt</th><th scope="col">Live</th></tr></thead><tbody id="targets"></tbody></table></div></details></section>
<section><h2>Targets importieren</h2><p>CSV mit den Spalten url, contact person, email und phone number.</p>
<form id="upload"><label>CSV-Datei<input id="csv" type="file" accept=".csv,text/csv" required /></label>
<button type="submit">Import bestätigen</button></form><p id="import-result" aria-live="polite"></p></section>`;

export const jobLayout = `
<section><header><h2>Aufträge</h2>
<button id="refresh-jobs" class="secondary" type="button">Aktualisieren</button></header>
<div class="table-scroll"><table><caption class="eyebrow">Verarbeitung und Fehler</caption><thead><tr><th scope="col">ID</th>
<th scope="col">Art</th><th scope="col">Status</th><th scope="col">Versuche</th><th scope="col">Fehler</th><th scope="col">Aktionen</th>
</tr></thead><tbody id="jobs"></tbody></table></div><pre id="job-log" aria-live="polite"></pre></section>`;

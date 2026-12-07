import type { JobPage } from "./generated/models/JobPage";
import { sectionLayout } from "./section-navigation";

export const jobViews = {
  RUNNING: "Läuft",
  WAITING: "Wartet",
  HISTORY: "Verlauf",
} satisfies Record<Exclude<keyof JobPage["counts"], "FAILED">, string>;
const listing = `<section id="job-list"><header><h2>Aufträge</h2>
<button id="refresh-jobs" class="secondary" type="button">Aktualisieren</button></header>
<form id="job-filters"><label>Suchen<input id="job-search" type="search" maxlength="200" placeholder="ID, Kunde, Domain oder Art" /></label>
<label>Zeilen je Seite<select id="job-size"><option>10</option><option>20</option><option>50</option></select></label>
<label id="job-result-field" hidden>Ergebnis<select id="job-result"><option value="ALL">Alle Ergebnisse</option>
<option value="DONE">Erfolgreich</option><option value="COMPLETED">Abgeschlossen mit Fehlern</option>
<option value="FAILED">Fehlgeschlagen</option><option value="CANCELLED">Abgebrochen</option>
</select></label><label class="job-checkbox"><input id="job-system" type="checkbox" />Systemaufträge anzeigen</label>
<button type="submit">Anwenden</button></form>
<p class="muted">Regelmäßige Systemaufträge sind standardmäßig ausgeblendet. Systemfehler bleiben sichtbar.
Verlauf enthält alle beendeten Aufträge einschließlich fehlgeschlagener und abgebrochener Aufträge.</p>
<p id="job-empty" hidden>Keine passenden Aufträge.</p><div class="table-scroll"><table class="jobs-table">
<caption class="eyebrow">Aktuelle Aufträge und vollständiger Verlauf</caption><thead><tr id="jobs-head">
<th scope="col">Auftrag</th><th scope="col">Kunde / Website</th><th scope="col">Aktueller Schritt</th>
<th scope="col">Zeitpunkt</th><th scope="col">Details</th></tr></thead><tbody id="jobs"></tbody></table></div>
<div class="actions"><button id="job-previous" class="secondary" type="button">Zurück</button>
<span id="job-page" aria-live="polite"></span><button id="job-next" class="secondary" type="button">Weiter</button></div>
<p id="job-updated" class="muted"></p></section>`;
export const jobPanels = Object.entries(jobViews).map(([id, label], index) => ({ id, label, content: index === 0 ? listing : "" }));
export const jobLayout = sectionLayout("jobs", "Auftragsansichten", jobPanels);

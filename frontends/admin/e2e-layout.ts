import { sectionLayout } from "./section-navigation";

export const e2eHistoryLayout = `<section aria-labelledby="e2e-history-title"><header>
<h2 id="e2e-history-title">E2E-Verlauf</h2><button id="e2e-history-refresh" class="secondary" type="button">Verlauf aktualisieren</button>
</header><form id="e2e-history-filters" class="e2e-filters">
<label>Test<select id="e2e-history-scenario"><option value="ALL">Alle Tests</option>
<option value="website-flow">Website-Gesamttest</option><option value="lead-flow">Freelancer → Admin</option>
<option value="website-preview-flow">Vorschau erstellen und annehmen</option>
<option value="website-update-flow">Portal-Änderung erstellen und annehmen</option></select></label>
<label>Ergebnis<select id="e2e-history-result"><option value="ALL">Alle Ergebnisse</option>
<option value="QUEUED">Eingeplant</option><option value="RUNNING">Läuft</option><option value="RESETTING">Wird bereinigt</option>
<option value="CANCELLING">Wird beendet</option><option value="PASSED">Bestanden</option><option value="FAILED">Fehlgeschlagen</option>
<option value="CANCELLED">Abgebrochen</option></select></label>
<label>Von<input id="e2e-history-from" type="date"></label><label>Bis einschließlich<input id="e2e-history-to" type="date"></label>
<button type="submit">Filtern</button></form><p id="e2e-history-status" role="status" aria-live="polite"></p>
<div id="e2e-history-list"></div><nav class="actions" aria-label="E2E-Verlaufsseiten">
<button id="e2e-history-previous" class="secondary" type="button">Vorherige Seite</button><span id="e2e-history-page"></span>
<button id="e2e-history-next" class="secondary" type="button">Nächste Seite</button></nav></section>`;

export function e2eLayout(catalog: string): string {
  return (
    `<div id="e2e-sequence-active" class="e2e-active" aria-label="Aktive E2E-Auswahlaufträge"></div>
<div id="e2e-active" class="e2e-active" aria-label="Aktive E2E-Läufe"></div>
<div id="e2e-action-status" role="status" aria-live="polite"></div>` +
    sectionLayout("e2e", "E2E-Ansichten", [
      { id: "catalog", label: "Katalog", content: catalog },
      { id: "history", label: "Verlauf", content: e2eHistoryLayout },
    ])
  );
}

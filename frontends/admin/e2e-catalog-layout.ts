import { mockLayout } from "./mock-layout";

export const e2eCatalogLayout = `<section aria-labelledby="e2e-catalog-title"><header>
<h2 id="e2e-catalog-title">E2E-Testkatalog</h2><div class="actions">
<button id="e2e-start-selected" type="button" disabled>Ausgewählte Tests starten</button>
<button id="e2e-start-all" class="secondary" type="button" disabled>Alle E2E-Tests starten</button>
<button id="e2e-catalog-refresh" class="secondary" type="button">Katalog aktualisieren</button></div></header>
<p>Die Auswahl wird auf dem Server gespeichert und nacheinander ausgeführt, auch wenn Sie diese Seite schließen.
Der nächste Test startet nach Abschluss der Bereinigung. Jeder Test erhält einen eigenen Bericht im Verlauf.</p>
<p id="e2e-catalog-status" role="status" aria-live="polite"></p><div id="e2e-catalog-list"></div></section>
<details class="e2e-selection-history"><summary>Auswahlaufträge und ihre Ergebnisse</summary>
<p id="e2e-sequence-status" role="status" aria-live="polite"></p><div id="e2e-sequence-history"></div>
<nav class="actions" aria-label="E2E-Auswahlseiten">
<button id="e2e-sequence-previous" class="secondary" type="button">Vorherige Auswahlseite</button>
<span id="e2e-sequence-page"></span>
<button id="e2e-sequence-next" class="secondary" type="button">Nächste Auswahlseite</button></nav></details>
<details class="e2e-selection-history"><summary>Voraussetzungen des Website-Gesamttests</summary>${mockLayout}</details>`;

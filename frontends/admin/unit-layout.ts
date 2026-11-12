import { sectionLayout } from "./section-navigation";

export const unitPanels = [
  {
    id: "catalog",
    label: "Katalog",
    content: `<section aria-labelledby="unit-catalog-title"><header><h3 id="unit-catalog-title">Unit-Testkatalog</h3>
<div class="actions"><button id="unit-start" type="button">Ausgewählte Tests starten</button>
<button id="unit-start-all" class="secondary" type="button">Alle Unit-Tests starten</button></div></header>
<p>Fachliche Prüfungen nach Bereichen, mit nachvollziehbaren Eingabefällen und deterministischen Property-Tests.
Die Unit-Tests verändern keine Geschäftsdaten und benötigen keine externen Dienste.</p><div id="unit-test-catalog"></div></section>`,
  },
  {
    id: "history",
    label: "Verlauf",
    content: `<section aria-labelledby="unit-history-title"><h3 id="unit-history-title">Unit-Testverlauf</h3>
<p id="unit-history-status" role="status" aria-live="polite"></p><div id="unit-test-reports"></div>
<nav class="actions" aria-label="Unit-Testverlaufsseiten">
<button id="unit-history-previous" class="secondary" type="button">Vorherige Seite</button><span id="unit-history-page"></span>
<button id="unit-history-next" class="secondary" type="button">Nächste Seite</button></nav></section>`,
  },
];

export const unitLayout = `<section><header><h2>Unit-Tests</h2>
<button id="unit-refresh" class="secondary" type="button">Testberichte aktualisieren</button></header>
<p id="unit-test-status" role="status" aria-live="polite"></p><div id="unit-test-active" class="e2e-active"></div>
${sectionLayout("unit", "Unit-Test-Ansichten", unitPanels)}</section>`;

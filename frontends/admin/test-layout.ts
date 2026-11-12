import { sectionLayout } from "./section-navigation";
import { e2eLayout } from "./e2e-layout";
import { e2eCatalogLayout } from "./e2e-catalog-layout";

const units = `<section><header><h2>Unit-Tests</h2><div class="actions">
<button id="unit-start" type="button">Ausgewählte Tests starten</button>
<button id="unit-start-all" class="secondary" type="button">Alle Unit-Tests starten</button>
<button id="unit-refresh" class="secondary" type="button">Testberichte aktualisieren</button></div></header>
<p>Fachliche Prüfungen nach Bereichen, mit nachvollziehbaren Eingabefällen und deterministischen Property-Tests.
Die Unit-Tests verändern keine Geschäftsdaten und benötigen keine externen Dienste.</p>
<p id="unit-test-status" role="status" aria-live="polite"></p><div id="unit-test-catalog"></div>
<h3>Testberichte</h3><div id="unit-test-reports"></div></section>`;

export const testPanels = [
  { id: "unit", label: "Unit-Tests", content: units },
  {
    id: "e2e",
    label: "End-to-End-Tests",
    content: e2eLayout(e2eCatalogLayout),
  },
];

export const testLayout = sectionLayout("tests", "Testarten", testPanels);

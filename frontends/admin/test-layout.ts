import { sectionLayout } from "./section-navigation";
import { mockLayout } from "./mock-layout";
import { e2eLayout } from "./e2e-layout";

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
    content: e2eLayout(
      mockLayout +
        `<section><h2>Freelancer bis Admin</h2>
<p>Prüft Desktop-Entwürfe mit Speichern, mobiles Speichern und Rückgängig sowie die bearbeiteten Leads im Admin.
Zwei eigene Testkontakte und zwei eigene Zugänge werden anschließend wieder entfernt. Es werden keine Kunden-Mails oder Bankabrufe ausgelöst.</p>
<div class="actions"><button id="lead-test-start" type="button" disabled>E2E-Test starten</button>
<button id="lead-test-refresh" class="secondary" type="button">Testberichte aktualisieren</button></div>
<p id="lead-test-status" role="status" aria-live="polite"></p>
<div id="lead-test-reports"></div></section>`,
    ),
  },
];

export const testLayout = sectionLayout("tests", "Testarten", testPanels);

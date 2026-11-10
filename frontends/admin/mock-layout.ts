export const mockLayout = `
<section aria-labelledby="mock-title"><header><h2 id="mock-title">Test-Websites</h2>
<div class="actions"><button id="mock-setup" type="button">Testkontakte und Freelancer einrichten</button>
<button id="mock-refresh" type="button" class="secondary">Aktualisieren</button></div></header>
<p>Die zwei festen Testkontakte haben eigene Originalseiten und einen eigenen Freelancer.
Ihre späteren Vorschauen und Live-Websites bleiben von diesen Originalen getrennt.</p>
<p>Die Zugangsdaten finden Sie im Bereich Freelancer.</p>
<p id="mock-status" role="status" aria-live="polite"></p><ul id="mock-websites" class="mock-sites"></ul>
<section aria-labelledby="mock-run-title"><h3 id="mock-run-title">Gesamttest</h3>
<p>Erstellt und prüft die Websites beider Testkunden, Bestellung, Rechnungs-PDF, Veröffentlichung und eine Portal-Änderung.
Nur Zahlungsbewertung und Rechnungsversand werden gemockt. Die erste Vorschau-Mail wird an die eigenen Testadressen gesendet.</p>
<p>Prüft außerdem die Vorschau-Löschung mit erhaltener Livewebsite und ohne Livewebsite einschließlich Quellordner.
Nach Erfolg oder Fehler werden eigene Testaufträge, Vorschauen und Live-Versionen entfernt und beide Testkontakte zurückgesetzt.</p>
<div class="actions"><button id="mock-run-start" type="button" disabled>Gesamttest starten</button>
<button id="mock-run-cancel" type="button" class="secondary" hidden>Test beenden und zurücksetzen</button>
<button id="mock-run-refresh" type="button" class="secondary">Teststatus aktualisieren</button></div>
<p id="mock-run-status" role="status" aria-live="polite"></p><div id="mock-runs" class="mock-runs"></div>
</section></section>`;

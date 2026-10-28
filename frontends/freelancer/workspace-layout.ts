export const workspaceLayout = `
<header><div><p class="eyebrow">Secret Webdesign · Freelancer</p><h1>Ihr nächster guter Kontakt.</h1><p id="username"></p></div>
<button id="logout" class="secondary" type="button">Abmelden</button></header>
<p id="notice" aria-live="polite"></p><div id="metrics" class="metrics" aria-label="Ihre Übersicht"></div>
<nav class="workspace-actions" aria-label="Lead-Bearbeitung">
<button id="processed-leads" class="secondary" type="button">Bearbeitete Leads</button>
<button id="process-leads" type="button">Leads abarbeiten</button>
<button id="reserve-leads" class="secondary" type="button">Neue Leads anfordern</button></nav>
<p id="reserve-state" aria-live="polite"></p>
<div id="lead-workspace"><div class="lead-desktop"><div class="actions">
<button id="save-leads" type="button" disabled>Änderungen speichern</button><p id="draft-count" aria-live="polite"></p>
</div><div id="desktop-leads"></div></div>
<dialog id="lead-dialog" aria-label="Lead abarbeiten"><div id="mobile-leads"></div></dialog></div>
<dialog id="statistics-dialog" aria-labelledby="statistics-title"><header><h2 id="statistics-title">Bearbeitete Leads</h2>
<button id="close-statistics" class="dialog-close secondary" type="button" aria-label="Statistik schließen">×</button></header>
<div id="statistics-chart" class="statistics-chart"></div><div class="actions statistics-navigation">
<button id="statistics-previous" class="secondary" type="button" aria-label="Vorheriges Diagramm">Zurück</button>
<span id="statistics-page" aria-live="polite"></span>
<button id="statistics-next" class="secondary" type="button" aria-label="Nächstes Diagramm">Weiter</button></div></dialog>`;

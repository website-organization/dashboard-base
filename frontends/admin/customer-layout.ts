import { sectionLayout } from "./section-navigation";
import { customerCategories } from "./customer-stages";

const listing = `<section id="customer-list"><header><h2>Kunden</h2>
<button id="refresh-customers" class="secondary" type="button">Aktualisieren</button></header>
<form id="customer-filters"><label>Suchen<input id="customer-search" type="search" maxlength="200" placeholder="ID, Kontakt oder Domain" /></label>
<label>Zeilen je Seite<select id="customer-size"><option>10</option><option>20</option><option>50</option></select></label>
<button type="submit">Anwenden</button></form><p id="customer-empty" hidden>Keine passenden Kunden.</p>
<div class="table-scroll"><table><caption class="eyebrow">Kunden nach Bearbeitungsstand</caption>
<thead><tr id="customer-columns"></tr></thead><tbody id="customers"></tbody></table></div><div class="actions">
<button id="customer-previous" class="secondary" type="button">Zurück</button><span id="customer-page" aria-live="polite"></span>
<button id="customer-next" class="secondary" type="button">Weiter</button></div>
<section id="customer-preparations" hidden><h3>Demos in Vorbereitung</h3>
<p>Diese Demos sind noch nicht bereit zur Abnahme. Öffnen Sie die Vorbereitung, um den Status zu prüfen oder die Erstellung fortzusetzen.</p>
<div class="table-scroll"><table><caption>Noch nicht abnahmebereite Demos</caption><thead><tr>
<th scope="col">Kontaktperson</th><th scope="col">Link</th><th scope="col">Vorschau-Healthcheck</th></tr></thead>
<tbody id="customer-preparing-rows"></tbody></table></div><div class="actions">
<button id="customer-preparing-previous" class="secondary" type="button">Zurück</button>
<span id="customer-preparing-page" aria-live="polite"></span>
<button id="customer-preparing-next" class="secondary" type="button">Weiter</button></div></section></section>`;

export const customerPanels = Object.entries(customerCategories)
  .filter(([id]) => id !== "DEMO_PREPARING")
  .map(([id, label], index) => ({ id, label, content: index === 0 ? listing : "" }));
export const customerLayout = sectionLayout("customers", "Kundenphasen", customerPanels);

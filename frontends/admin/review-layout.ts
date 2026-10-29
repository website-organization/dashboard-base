import { approvalLayout } from "./approval-layout";

export const reviewLayout = `
<section><h2>Website prüfen und freigeben</h2><p>Vorschau mit der zugeordneten Kunden-ID öffnen und die Desktop-/Mobilprüfung durchführen.</p>
<form id="review-request"><label>Website-Slug<input id="review-slug" type="text" required maxlength="80" pattern="[a-z0-9]+(-[a-z0-9]+)*" />
</label>
<button type="submit">Website zur Prüfung auswählen</button></form><div id="review-details" hidden>
<p><a id="review-url" href="#review-request" target="_blank" rel="noopener noreferrer">Website öffnen</a></p>
<label>Kunden-ID / Vorschaupasswort<input id="review-password" type="password" readonly autocomplete="off" /></label>
<div class="actions"><button id="review-reveal" class="secondary" type="button">Passwort anzeigen</button>
<button id="review-copy" class="secondary" type="button">Passwort kopieren</button></div>
<p id="review-copy-result" class="copy-feedback" role="status" aria-live="polite"></p><p id="review-expiry"></p>
<button id="review-health" class="secondary" type="button">Healthcheck durchführen</button>
<p id="review-health-result" aria-live="polite"></p>
<p>Die Kundenfreigabe erfolgt erst nach den bestätigten Desktop- und Mobilprüfungen.</p>${approvalLayout}</div></section>`;

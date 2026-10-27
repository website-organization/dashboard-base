export const approvalLayout = `
<div><h3>Kundenfreigabe</h3><p id="approval-state" aria-live="polite"></p>
<form id="preview-approval" hidden><fieldset><legend>Diese Website-Version tatsächlich geprüft</legend>
<label><input id="approval-desktop_navigation" type="checkbox" required />Desktop: Navigation und Links</label>
<label><input id="approval-desktop_layout" type="checkbox" required />Desktop: Layout und Lesbarkeit</label>
<label><input id="approval-desktop_media" type="checkbox" required />Desktop: Bilder, Videos und Medien</label>
<label><input id="approval-desktop_functions" type="checkbox" required />Desktop: Formulare und vorhandene Funktionen</label>
<label><input id="approval-mobile_navigation" type="checkbox" required />Mobil: Navigation und Links</label>
<label><input id="approval-mobile_layout" type="checkbox" required />Mobil: Layout und Lesbarkeit</label>
<label><input id="approval-mobile_media" type="checkbox" required />Mobil: Bilder, Videos und Medien</label>
<label><input id="approval-mobile_functions" type="checkbox" required />Mobil: Formulare und vorhandene Funktionen</label>
</fieldset><label><input id="approval-confirmed" type="checkbox" required />
Ich bestätige die durchgeführten Prüfungen dieser Version und gebe die Vorschau für den Kunden frei.</label>
<button type="submit">Für Kunden freigeben</button></form></div>`;

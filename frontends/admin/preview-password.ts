import type { AdminPreviewApi } from "./generated/apis/AdminPreviewApi";
import { element, onAction } from "../shared/elements";

export const previewPasswordLayout = `<section><h2>Admin</h2><h3>Vorschaupasswort</h3>
<p>Ein gemeinsames Passwort für die Admin-Abnahme und alle verfügbaren Demo-Vorschauen. Ein Benutzername ist dafür nicht erforderlich.</p>
<label for="admin-preview-password">Vorschaupasswort<input id="admin-preview-password" type="text" readonly autocomplete="off" /></label>
<div class="actions"><button id="admin-preview-generate" type="button">Vorschaupasswort generieren</button>
<button id="admin-preview-copy" class="secondary" type="button" disabled>Passwort kopieren</button></div>
<p id="admin-preview-status" role="status" aria-live="polite"></p></section>`;

export function previewPasswordSettings(client: AdminPreviewApi): () => Promise<void> {
  let version = 0;
  async function refresh(): Promise<void> {
    const settings = await client.getAdminPreviewPassword();
    version = settings.version;
    element<HTMLInputElement>("#admin-preview-password").value = settings.password ?? "";
    element<HTMLButtonElement>("#admin-preview-copy").disabled = !settings.password;
    element("#admin-preview-status").textContent = settings.password ? "Vorschaupasswort eingerichtet." : "Noch kein Vorschaupasswort erzeugt.";
  }
  onAction("#admin-preview-generate", async () => {
    await client.generateAdminPreviewPassword({ adminPreviewGenerate: { version, confirmed: true } });
    await refresh();
    element("#admin-preview-status").textContent = "Neues Vorschaupasswort erzeugt. Bisherige Admin-Vorschausitzungen sind abgemeldet.";
  });
  onAction("#admin-preview-copy", async () => {
    await navigator.clipboard.writeText(element<HTMLInputElement>("#admin-preview-password").value);
    element("#admin-preview-status").textContent = "Vorschaupasswort kopiert.";
  });
  return refresh;
}

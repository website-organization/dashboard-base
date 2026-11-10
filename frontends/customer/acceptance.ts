import { PortalAcceptanceApi } from "../admin/generated/apis/PortalAcceptanceApi";
import type { PortalState } from "../admin/generated/models/PortalState";
import { node } from "./dom";

export function renderAcceptance(state: PortalState): void {
  const form = node<HTMLFormElement>("#accept-preview");
  const version = state.preview_version ?? "";
  if (form.dataset.version !== version) form.reset();
  form.dataset.version = version;
  form.dataset.orderingUrl = state.ordering_url ?? "";
  form.hidden = !state.preview_available || !state.acceptance_token;
  node<HTMLInputElement>('[name="confirmation_token"]', form).value = state.acceptance_token ?? "";
  node<HTMLInputElement>('[name="csrf_token"]', form).value = state.csrf_token;
  const button = node<HTMLButtonElement>('button[type="submit"]', form);
  button.textContent = state.ordering_url ? "Vorschau akzeptieren und Rechnung anfordern" : "Diese Version annehmen";
  button.disabled = button.dataset.busy === "true" || form.hidden;
}

export async function submitAcceptance(
  form: HTMLFormElement,
  csrf: string,
  notice: (message: string) => void,
  refresh: () => Promise<void>,
): Promise<void> {
  const button = node<HTMLButtonElement>('button[type="submit"]', form);
  if (button.disabled) return;
  button.disabled = true;
  button.dataset.busy = "true";
  try {
    const confirmed = node<HTMLInputElement>('[name="confirmed"]', form).checked;
    if (!confirmed) throw new Error("Bitte bestätigen Sie, dass Sie diese Vorschau annehmen möchten.");
    notice("");
    await new PortalAcceptanceApi({ csrfToken: () => csrf }).acceptCustomerPortalPreview({
      csrfToken: csrf,
      confirmationToken: node<HTMLInputElement>('[name="confirmation_token"]', form).value,
      confirmed,
    });
    await refresh();
    if (form.dataset.orderingUrl) {
      location.assign(form.dataset.orderingUrl);
      return;
    }
    notice("Ihre Vorschau wurde angenommen. Diesen Stand verwenden wir für die Freischaltung Ihrer Website.");
  } catch (error) {
    notice(error instanceof Error ? error.message : "Die Vorschau konnte nicht angenommen werden.");
    await refresh();
  } finally {
    delete button.dataset.busy;
    button.disabled = form.hidden;
  }
}

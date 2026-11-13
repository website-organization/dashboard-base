import { PortalUndoApi } from "../admin/generated/apis/PortalUndoApi";
import type { PortalState } from "../admin/generated/models/PortalState";
import { node } from "./dom";

export function renderUndo(state: PortalState): void {
  const form = node<HTMLFormElement>("#undo-preview");
  const version = state.preview_version ?? "";
  if (form.dataset.version !== version) form.reset();
  form.dataset.version = version;
  form.hidden = !state.undo_token || state.active_request;
  node<HTMLInputElement>('[name="confirmation_token"]', form).value = state.undo_token ?? "";
  node<HTMLInputElement>('[name="csrf_token"]', form).value = state.csrf_token;
  const button = node<HTMLButtonElement>('button[type="submit"]', form);
  button.disabled = button.dataset.busy === "true" || form.hidden;
}

export async function submitUndo(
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
    if (!confirmed) throw new Error("Bitte bestätigen Sie die Rücknahme der letzten Demo-Änderung.");
    notice("");
    await new PortalUndoApi({ csrfToken: () => csrf }).undoCustomerPortalPreview({
      csrfToken: csrf,
      confirmationToken: node<HTMLInputElement>('[name="confirmation_token"]', form).value,
      confirmed,
    });
    await refresh();
    notice("Die letzte Demo-Änderung wird zurückgenommen. Sobald der vorherige Stand wieder bereit ist, aktualisiert sich die Vorschau.");
  } catch (error) {
    notice(error instanceof Error ? error.message : "Die Demo-Änderung konnte nicht zurückgenommen werden.");
    await refresh();
  } finally {
    delete button.dataset.busy;
    button.disabled = form.hidden;
  }
}

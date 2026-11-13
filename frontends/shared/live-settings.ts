import { liveView } from "./live-view";

export function liveSettings<T extends { version: number }>(
  form: HTMLFormElement,
  tables: string[],
  load: () => Promise<T>,
  show: (value: T) => void,
  message: HTMLElement,
): { accept: (value: T) => boolean } {
  let edited = false;
  let version = -1;
  let signature = "";
  let revision = 0;
  const changed = (): void => {
    edited = true;
  };
  form.addEventListener("input", changed);
  form.addEventListener("change", changed);
  liveView({
    element: form,
    tables,
    refresh: async () => {
      const requested = ++revision;
      const value = await load();
      if (requested !== revision || value.version < version || JSON.stringify(value) === signature) return;
      if (edited) {
        message.textContent =
          "Die gespeicherten Angaben wurden geändert. Ihre Eingaben bleiben erhalten. Zum Abgleichen die Einstellungen neu laden.";
        return;
      }
      show(value);
      message.textContent = "Gespeicherte Angaben automatisch aktualisiert.";
    },
  });
  return {
    accept: (value) => {
      if (value.version < version) return false;
      version = value.version;
      signature = JSON.stringify(value);
      edited = false;
      revision++;
      return true;
    },
  };
}

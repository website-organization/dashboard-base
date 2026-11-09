import { node } from "./dom";

export function selectedFiles(form: HTMLFormElement): File[] {
  return [...(node<HTMLInputElement>('[name="attachments"]', form).files ?? [])];
}

export function renderFiles(form: HTMLFormElement): void {
  const container = node("[data-selected-files]", form);
  container.replaceChildren();
  for (const [index, file] of selectedFiles(form).entries()) {
    const item = document.createElement("span");
    item.className = "file-chip";
    const name = document.createElement("span");
    name.textContent = file.name;
    const remove = document.createElement("button");
    remove.type = "button";
    remove.className = "file-remove";
    remove.textContent = "×";
    remove.setAttribute("aria-label", `${file.name} entfernen`);
    remove.addEventListener("click", () => {
      const transfer = new DataTransfer();
      selectedFiles(form)
        .filter((_, position) => position !== index)
        .forEach((value) => transfer.items.add(value));
      node<HTMLInputElement>('[name="attachments"]', form).files = transfer.files;
      renderFiles(form);
    });
    item.append(name, remove);
    container.append(item);
  }
}

export function validateFiles(files: File[]): void {
  if (files.length > 8 || files.some((file) => file.size > 6 * 1024 * 1024) || files.reduce((sum, file) => sum + file.size, 0) > 8 * 1024 * 1024) {
    throw new Error("Bitte höchstens 8 Dateien mit je 6 MB und insgesamt 8 MB auswählen.");
  }
}

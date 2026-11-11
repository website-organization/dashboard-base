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

export function validateFiles(files: readonly Pick<File, "size" | "type">[]): void {
  if (files.some((file) => !Number.isSafeInteger(file.size) || file.size < 0)) throw new Error("Dateigröße konnte nicht geprüft werden.");
  const oversized = files.some((file) => file.size > (file.type === "video/mp4" || file.type === "video/webm" ? 20 : 6) * 1024 * 1024);
  if (files.length > 8 || oversized || files.reduce((sum, file) => sum + file.size, 0) > 32 * 1024 * 1024) {
    throw new Error("Höchstens 8 Dateien: Bilder/PDFs je 6 MB, MP4-/WebM-Videos je 20 MB, insgesamt 32 MB.");
  }
}

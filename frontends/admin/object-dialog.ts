let sequence = 0;

export function objectDialog(title: string, content: HTMLElement): HTMLDialogElement {
  const dialog = document.createElement("dialog");
  dialog.className = "object-dialog";
  const header = document.createElement("header");
  const heading = document.createElement("h2");
  heading.id = `object-dialog-title-${++sequence}`;
  heading.textContent = title;
  dialog.setAttribute("aria-labelledby", heading.id);
  const close = document.createElement("button");
  close.type = "button";
  close.className = "secondary";
  close.textContent = "Schließen";
  close.addEventListener("click", () => dialog.close());
  header.append(heading, close);
  dialog.append(header, content);
  dialog.addEventListener("close", () => dialog.remove(), { once: true });
  document.body.append(dialog);
  dialog.showModal();
  return dialog;
}

import { onAction } from "../shared/elements";

const timers = new WeakMap<HTMLElement, ReturnType<typeof setTimeout>>();

export async function copyIdentifier(identifier: string, feedback: HTMLElement): Promise<void> {
  feedback.textContent = "";
  await navigator.clipboard.writeText(identifier);
  clearTimeout(timers.get(feedback));
  if (!feedback.isConnected || feedback.closest("[hidden]")) return;
  feedback.textContent = "Kunden-ID kopiert.";
  timers.set(
    feedback,
    setTimeout(() => {
      feedback.textContent = "";
    }, 3000),
  );
}

export function websiteCopy(target: HTMLTableCellElement, slug: string, identifier: string): void {
  const copy = document.createElement("button");
  copy.type = "button";
  copy.className = "secondary";
  copy.textContent = "ID kopieren";
  copy.id = `website-code-${slug}`;
  const feedback = document.createElement("span");
  feedback.className = "copy-feedback";
  feedback.setAttribute("role", "status");
  feedback.setAttribute("aria-live", "polite");
  target.append(copy, feedback);
  onAction(`#${copy.id}`, async () => {
    await copyIdentifier(identifier, feedback);
  });
}

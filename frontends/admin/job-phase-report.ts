import { phaseCopyText } from "./job-phase-copy";

export async function detachedPhaseReport(source: HTMLDetailsElement, content: HTMLElement): Promise<string> {
  const root = document.createElement("details");
  const title = source.querySelector(":scope > summary")?.cloneNode(true);
  if (title) root.append(title);
  root.append(content);
  const container = document.createElement("div");
  container.hidden = true;
  container.append(root);
  document.body.append(container);
  try {
    return await phaseCopyText(root);
  } finally {
    container.remove();
  }
}

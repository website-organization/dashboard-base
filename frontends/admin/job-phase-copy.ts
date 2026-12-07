function contentText(node: Node): string {
  if (node.nodeType === Node.TEXT_NODE) return (node.textContent ?? "").replace(/\s+/gu, " ");
  if (!(node instanceof HTMLElement) || node.dataset.phaseCopyControl !== undefined || ["BUTTON", "PROGRESS"].includes(node.tagName)) return "";
  if (node.hidden) return "";
  if (node.tagName === "PRE") return "\n" + node.textContent + "\n";
  if (node.tagName === "BR") return "\n";
  const text = Array.from(node.childNodes).map(contentText).join("");
  if (node.tagName === "A") {
    const address = node.getAttribute("href");
    return address && text.trim() !== address ? `${text.trim()} (${address})` : text;
  }
  if (["OL", "UL"].includes(node.tagName))
    return (
      "\n" +
      Array.from(node.children)
        .map((child, index) => `${node.tagName === "OL" ? `${index + 1}.` : "-"} ${contentText(child).trim()}`)
        .join("\n") +
      "\n"
    );
  if (node.tagName === "DT") return text.trim() + ": ";
  if (node.tagName === "DD") return text.trim() + "\n";
  if (["DETAILS", "SUMMARY", "P", "DIV", "SECTION", "DL", "H4", "H5"].includes(node.tagName)) return "\n" + text.trim() + "\n";
  if (node.classList.contains("job-phase-timing")) return "\n" + text;
  return text;
}

export function phaseCopyText(root: HTMLDetailsElement): string {
  const states = new Map<HTMLDetailsElement, boolean>();
  try {
    while (true) {
      const pending = [root, ...root.querySelectorAll<HTMLDetailsElement>("details")].filter((panel) => !states.has(panel));
      if (!pending.length) break;
      for (const panel of pending) {
        states.set(panel, panel.open);
        panel.open = true;
        panel.dispatchEvent(new Event("toggle"));
      }
    }
    return contentText(root)
      .replace(/[\t ]+\n/gu, "\n")
      .replace(/\n{3,}/gu, "\n\n")
      .trim();
  } finally {
    for (const [panel, open] of states) panel.open = open;
  }
}

export function phaseCopyControls(
  root: HTMLDetailsElement,
  name: string,
  position: number,
  round?: number,
  prepare?: () => Promise<void>,
): HTMLElement {
  const controls = document.createElement("span");
  controls.className = "job-phase-copy";
  controls.dataset.phaseCopyControl = "true";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.textContent = "Kopieren";
  button.setAttribute("aria-label", `${name}: Phasendetails kopieren`);
  const feedback = document.createElement("span");
  feedback.setAttribute("role", "status");
  feedback.setAttribute("aria-live", "polite");
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    button.disabled = true;
    feedback.textContent = "";
    const heading = `${round === undefined ? "" : `Schleife ${round} · `}Phase ${position}`;
    void (async () => {
      try {
        await prepare?.();
        const text = `${heading}\n\n${phaseCopyText(root)}`;
        await navigator.clipboard.writeText(text);
        feedback.textContent = "Kopiert.";
      } catch {
        feedback.textContent = "Kopieren fehlgeschlagen.";
      } finally {
        button.disabled = false;
      }
    })();
  });
  controls.append(button, feedback);
  return controls;
}

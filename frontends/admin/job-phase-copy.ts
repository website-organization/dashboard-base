import { loadPanel } from "./job-panel-loading";
import { retainPanelContent } from "./job-panel-snapshot";
import { copyText } from "../shared/copy-text";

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

export async function phaseCopyText(root: HTMLDetailsElement): Promise<string> {
  const states = new Map<HTMLDetailsElement, boolean>();
  const release = retainPanelContent(root);
  try {
    while (true) {
      const pending = [root, ...root.querySelectorAll<HTMLDetailsElement>("details")].filter((panel) => !states.has(panel));
      if (!pending.length) break;
      for (const panel of pending) {
        states.set(panel, panel.open);
        panel.open = true;
        panel.dispatchEvent(new Event("toggle"));
        await loadPanel(panel);
      }
    }
    return contentText(root)
      .replace(/[\t ]+\n/gu, "\n")
      .replace(/\n{3,}/gu, "\n\n")
      .trim();
  } finally {
    for (const [panel, open] of states) panel.open = open;
    release();
  }
}

export function phaseCopyControls(
  root: HTMLDetailsElement,
  name: string,
  position: number,
  round?: number,
  prepare?: () => Promise<void>,
  report?: () => Promise<string>,
): HTMLElement {
  const controls = document.createElement("span");
  controls.className = "job-phase-copy";
  controls.dataset.phaseCopyControl = "true";
  const button = document.createElement("button");
  button.type = "button";
  button.className = "secondary";
  button.textContent = "Kopieren";
  button.setAttribute("aria-label", `${name}: Phasendetails kopieren`);
  const download = document.createElement("button");
  download.type = "button";
  download.className = "secondary";
  download.textContent = "Berichtsdatei herunterladen";
  download.setAttribute("aria-label", `${name}: Berichtsdatei herunterladen`);
  const feedback = document.createElement("span");
  feedback.setAttribute("role", "status");
  feedback.setAttribute("aria-live", "polite");
  async function reportText(download = false): Promise<string> {
    const heading = `${round === undefined ? "" : `Schleife ${round} · `}Phase ${position}`;
    if (download) return `${heading}\n\n${report ? await report() : await phaseCopyText(root.cloneNode(true) as HTMLDetailsElement)}`;
    await prepare?.();
    return `${heading}\n\n${await phaseCopyText(root)}`;
  }
  let prepared: string | undefined;
  function copyPrepared(): void {
    if (prepared === undefined) return;
    if (copyText(prepared, controls)) {
      prepared = undefined;
      button.textContent = "Kopieren";
      feedback.textContent = "Kopiert.";
    } else {
      button.textContent = "Jetzt kopieren";
      feedback.textContent = "Bericht vorbereitet. Zum Kopieren erneut klicken.";
    }
  }
  button.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    if (prepared !== undefined) {
      copyPrepared();
      return;
    }
    button.disabled = true;
    download.disabled = true;
    feedback.textContent = "Details werden zum Kopieren geladen …";
    void (async () => {
      try {
        prepared = await reportText();
        copyPrepared();
      } catch {
        feedback.textContent = "Kopieren fehlgeschlagen.";
      } finally {
        button.disabled = false;
        download.disabled = false;
      }
    })();
  });
  download.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();
    button.disabled = download.disabled = true;
    feedback.textContent = "Berichtsdatei wird erstellt …";
    void (async () => {
      try {
        const text = await reportText(true);
        const job = root
          .closest("dialog")
          ?.querySelector("header h2")
          ?.textContent?.match(/^Auftrag #(\d+)$/u)?.[1];
        const url = URL.createObjectURL(new Blob([text], { type: "text/plain;charset=utf-8" }));
        const link = document.createElement("a");
        link.href = url;
        link.download = `${job ? `auftrag-${job}-` : ""}phase-${position}${round === undefined ? "" : `-durchlauf-${round}`}.txt`;
        controls.append(link);
        link.click();
        link.remove();
        setTimeout(() => URL.revokeObjectURL(url), 1000);
        feedback.textContent = "Berichtsdatei heruntergeladen.";
      } catch {
        feedback.textContent = "Berichtsdatei konnte nicht erstellt werden.";
      } finally {
        button.disabled = download.disabled = false;
      }
    })();
  });
  controls.append(button, download, feedback);
  return controls;
}

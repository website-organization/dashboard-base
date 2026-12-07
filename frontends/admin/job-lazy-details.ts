export function jobLazyDetails(title: string, load: () => Promise<HTMLElement>) {
  const element = document.createElement("details");
  const summary = document.createElement("summary");
  const content = document.createElement("div");
  element.append(summary, content);
  let version = "";
  let loaded: string | null = null;
  let busy = false;
  async function refresh(): Promise<void> {
    if (!element.open || busy || loaded === version || !element.isConnected) return;
    busy = true;
    const requested = version;
    content.setAttribute("aria-busy", "true");
    if (!content.childNodes.length) content.textContent = "Details werden geladen …";
    try {
      const result = await load();
      if (requested === version && element.isConnected) {
        replacePanelContent(content, result);
        loaded = requested;
      }
    } catch {
      if (requested === version && element.isConnected) {
        const message = document.createElement("p");
        message.textContent = "Details konnten nicht geladen werden.";
        message.setAttribute("role", "alert");
        const retry = document.createElement("button");
        retry.type = "button";
        retry.textContent = "Erneut laden";
        retry.addEventListener("click", () => void refresh());
        content.replaceChildren(message, retry);
      }
    } finally {
      busy = false;
      content.setAttribute("aria-busy", "false");
      if (requested !== version) void refresh();
    }
  }
  element.addEventListener("toggle", () => void refresh());
  function update(label: string, next: string): void {
    summary.textContent = label;
    version = next;
    void refresh();
  }
  update(title, "");
  return { element, update };
}
import { replacePanelContent } from "./job-panel-retention";

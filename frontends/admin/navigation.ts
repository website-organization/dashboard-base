import { element } from "../shared/elements";
import { adminPanels } from "./layout";
import { savedState, saveState } from "./table-state";

export function adminNavigation(): void {
  const saved = savedState("navigation");
  function select(identifier: string): void {
    if (!adminPanels.some((panel) => panel.id === identifier)) return;
    for (const feedback of document.querySelectorAll(".copy-feedback")) feedback.textContent = "";
    for (const { id } of adminPanels) {
      const current = id === identifier;
      const button = element<HTMLButtonElement>(`#tab-${id}`);
      button.setAttribute("aria-selected", String(current));
      button.tabIndex = current ? 0 : -1;
      element(`#panel-${id}`).hidden = !current;
    }
    saveState("navigation", { tab: identifier });
    history.replaceState(null, "", `#${identifier}`);
  }
  for (const { id } of adminPanels) {
    const button = element<HTMLButtonElement>(`#tab-${id}`);
    button.addEventListener("click", () => select(id));
    button.addEventListener("keydown", (event) => {
      const index = adminPanels.findIndex((panel) => panel.id === id);
      const destination = {
        ArrowRight: (index + 1) % adminPanels.length,
        ArrowLeft: (index + adminPanels.length - 1) % adminPanels.length,
        Home: 0,
        End: adminPanels.length - 1,
      }[event.key];
      if (destination === undefined) return;
      event.preventDefault();
      const target = adminPanels[destination].id;
      select(target);
      element<HTMLButtonElement>(`#tab-${target}`).focus();
    });
  }
  const requested = location.hash === "#targets" ? "leads" : location.hash.slice(1);
  const savedTab = saved.tab === "targets" ? "leads" : saved.tab;
  const restored = typeof savedTab === "string" && adminPanels.some((panel) => panel.id === savedTab) ? savedTab : "leads";
  select(adminPanels.some((panel) => panel.id === requested) ? requested : restored);
  window.addEventListener("hashchange", () => select(location.hash === "#targets" ? "leads" : location.hash.slice(1)));
  for (const name of ["website"]) {
    const details = element<HTMLDetailsElement>(`#${name}-collapse`);
    const state = savedState(`${name}-collapse`);
    if (typeof state.open === "boolean") details.open = state.open;
    details.addEventListener("toggle", () => saveState(`${name}-collapse`, { open: details.open }));
  }
}

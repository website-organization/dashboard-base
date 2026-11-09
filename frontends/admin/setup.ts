import { element } from "../shared/elements";
import { savedState, saveState } from "./table-state";
import { offerLayout } from "./offer-layout";
import { billingLayout } from "./billing-layout";
import { hostingLayout } from "./hosting-layout";
import { mockLayout } from "./mock-layout";

const panels = [
  { id: "offer", label: "Angebot", content: offerLayout },
  { id: "billing", label: "Rechnungssteller", content: billingLayout },
  { id: "hosting", label: "Hosting-Server", content: hostingLayout },
  { id: "mock", label: "Test-Websites", content: mockLayout },
];

export const setupLayout = `
<div class="admin-tabs setup-tabs" role="tablist" aria-label="Setup-Bereiche">${panels
  .map(
    ({ id, label }) =>
      `<button type="button" id="setup-tab-${id}" role="tab" aria-controls="setup-panel-${id}" aria-selected="false" tabindex="-1">
${label}</button>`,
  )
  .join("")}</div>${panels
  .map(({ id, content }) => `<div id="setup-panel-${id}" role="tabpanel" aria-labelledby="setup-tab-${id}" tabindex="0" hidden>${content}</div>`)
  .join("")}`;

export function setupNavigation(): void {
  function select(identifier: string): void {
    for (const { id } of panels) {
      const current = id === identifier;
      const button = element<HTMLButtonElement>(`#setup-tab-${id}`);
      button.setAttribute("aria-selected", String(current));
      button.tabIndex = current ? 0 : -1;
      element(`#setup-panel-${id}`).hidden = !current;
    }
    saveState("setup-navigation", { tab: identifier });
  }
  for (const { id } of panels) {
    const button = element<HTMLButtonElement>(`#setup-tab-${id}`);
    button.addEventListener("click", () => select(id));
    button.addEventListener("keydown", (event) => {
      const index = panels.findIndex((panel) => panel.id === id);
      const destination = {
        ArrowRight: (index + 1) % panels.length,
        ArrowLeft: (index + panels.length - 1) % panels.length,
        Home: 0,
        End: panels.length - 1,
      }[event.key];
      if (destination === undefined) return;
      event.preventDefault();
      const target = panels[destination].id;
      select(target);
      element<HTMLButtonElement>(`#setup-tab-${target}`).focus();
    });
  }
  const saved = savedState("setup-navigation").tab;
  select(typeof saved === "string" && panels.some((panel) => panel.id === saved) ? saved : "offer");
}

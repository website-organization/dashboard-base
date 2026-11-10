import { element } from "../shared/elements";
import { savedState, saveState } from "./table-state";

export interface SectionPanel {
  id: string;
  label: string;
  content: string;
}

export function sectionLayout(identifier: string, label: string, panels: SectionPanel[]): string {
  const tabs = panels
    .map(
      ({ id, label: title }) =>
        `<button type="button" id="${identifier}-tab-${id}" role="tab" aria-controls="${identifier}-panel-${id}"
aria-selected="false" tabindex="-1">${title}</button>`,
    )
    .join("");
  const content = panels
    .map(
      ({ id, content: body }) =>
        `<div id="${identifier}-panel-${id}" role="tabpanel" aria-labelledby="${identifier}-tab-${id}" tabindex="0" hidden>${body}</div>`,
    )
    .join("");
  return `<div class="admin-tabs section-tabs" role="tablist" aria-label="${label}">${tabs}</div>${content}`;
}

export function sectionNavigation(identifier: string, panels: SectionPanel[], changed?: (id: string) => void): void {
  function select(id: string): void {
    for (const panel of panels) {
      const selected = panel.id === id;
      const button = element<HTMLButtonElement>(`#${identifier}-tab-${panel.id}`);
      button.setAttribute("aria-selected", String(selected));
      button.tabIndex = selected ? 0 : -1;
      element(`#${identifier}-panel-${panel.id}`).hidden = !selected;
    }
    saveState(`${identifier}-navigation`, { tab: id });
    changed?.(id);
  }
  for (const panel of panels) {
    const button = element<HTMLButtonElement>(`#${identifier}-tab-${panel.id}`);
    button.addEventListener("click", () => select(panel.id));
    button.addEventListener("keydown", (event) => {
      const index = panels.indexOf(panel);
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
      element<HTMLButtonElement>(`#${identifier}-tab-${target}`).focus();
    });
  }
  const saved = savedState(`${identifier}-navigation`).tab;
  select(typeof saved === "string" && panels.some((panel) => panel.id === saved) ? saved : panels[0].id);
}

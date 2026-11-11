import type { AdminTestDefinition } from "./generated/models/AdminTestDefinition";

export function unitCatalog(
  definitions: AdminTestDefinition[],
  start: (identifiers: string[]) => Promise<void>,
  failed: (error: unknown) => void,
): HTMLElement[] {
  const groups = [...new Set(definitions.map((definition) => definition.group))];
  return groups.map((group) => {
    const selected = definitions.filter((definition) => definition.group === group);
    const section = document.createElement("section");
    section.className = "unit-group";
    const header = document.createElement("header");
    const title = document.createElement("h3");
    title.textContent = `${selected[0].group_name} · ${selected.length} Prüfungen`;
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.dataset.unitGroup = group;
    button.textContent = "Bereich starten";
    button.setAttribute("aria-label", `${selected[0].group_name} vollständig starten`);
    button.addEventListener("click", () => void start(selected.map((definition) => definition.id)).catch(failed));
    header.append(title, button);
    const list = document.createElement("ul");
    list.className = "test-catalog";
    for (const definition of selected) {
      const item = document.createElement("li");
      const label = document.createElement("label");
      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.value = definition.id;
      checkbox.checked = true;
      label.append(checkbox, document.createTextNode(definition.name + (definition.kind === "PROPERTY" ? " · Property-Test" : "")));
      const single = document.createElement("button");
      single.id = `unit-${definition.id}`;
      single.type = "button";
      single.className = "secondary";
      single.textContent = "Einzeln starten";
      single.setAttribute("aria-label", `${definition.name} einzeln starten`);
      single.addEventListener("click", () => void start([definition.id]).catch(failed));
      item.append(label, single);
      list.append(item);
    }
    section.append(header, list);
    return section;
  });
}

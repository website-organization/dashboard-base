import type { JobWebsiteMappedElement } from "./generated/models/JobWebsiteMappedElement";

const necessity = { REQUIRED: "Zwingend notwendig", USEFUL: "Sinnvoll zu übernehmen", UNNECESSARY: "Entbehrlich" };
const treatment = { PRESERVE: "Übernehmen", IMPROVE: "Zu verbessern", REPLACE: "Gleichwertig zu ersetzen", DISCARD: "Zu verwerfen" };

export function planningText(value: string): HTMLParagraphElement {
  const paragraph = document.createElement("p");
  paragraph.textContent = value;
  return paragraph;
}

export function planningDetails(label: string, key: string): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.panelKey = key;
  const summary = document.createElement("summary");
  summary.textContent = label;
  details.append(summary);
  return details;
}

export function whenPlanningOpens(details: HTMLDetailsElement, render: () => void): void {
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    render();
  });
}

export function jobWebsiteMapping(elements: JobWebsiteMappedElement[], key: string): HTMLElement {
  const list = document.createElement("ul");
  for (const element of elements) {
    const item = document.createElement("li");
    const detail = planningDetails(`${element.kind} · ${necessity[element.necessity]} · ${treatment[element.treatment]}`, `${key}-${element.id}`);
    whenPlanningOpens(detail, () => {
      detail.append(planningText(element.id), planningText(element.original), planningText(element.reason));
      if (element.replacement) detail.append(planningText(`Ersatzlösung: ${element.replacement}`));
      for (const place of element.placements) detail.append(planningText(place));
    });
    item.append(detail);
    list.append(item);
  }
  return list;
}

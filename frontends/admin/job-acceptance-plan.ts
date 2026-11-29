import type { JobAcceptancePlan } from "./generated/models/JobAcceptancePlan";

export function jobAcceptancePlan(plan: JobAcceptancePlan | null): HTMLElement {
  const details = document.createElement("details");
  details.hidden = !plan;
  if (!plan) return details;
  const title = document.createElement("summary");
  title.textContent = `Prüfplan · ${plan.pages.length} Originalseiten · ${plan.complete ? "Vollständig" : "Noch unvollständig"}`;
  details.append(title);
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    const basis = document.createElement("p");
    basis.textContent = `Originalbestand: ${plan.original_sha256 ?? "Noch offen"} · Website-Stand: ${plan.website_sha256 ?? "Noch offen"}`;
    details.append(basis);
    const pages = document.createElement("ol");
    for (const page of plan.pages) {
      const item = document.createElement("li");
      const label = document.createElement("strong");
      label.textContent = `${page.path} · ${page.language ?? "Sprache nicht angegeben"}`;
      const original = document.createElement("p");
      original.textContent = `Original: ${page.original_url}`;
      const required = document.createElement("p");
      required.textContent = `Inhalte, Links und Medien abgleichen; Darstellung und Funktionen bei ${page.viewports.join(" und ")} Pixeln prüfen.`;
      item.append(label, original, required);
      const cases = document.createElement("ul");
      for (const scenario of page.cases) {
        const entry = document.createElement("li");
        entry.textContent = `${scenario.description} · ${scenario.path} · ${scenario.id}`;
        cases.append(entry);
      }
      item.append(cases);
      pages.append(item);
    }
    details.append(pages);
  });
  return details;
}

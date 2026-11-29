const labels: Record<string, string> = {
  cases: "Prüffälle",
  steps: "Prüfschritte",
  capabilities: "Originalfähigkeiten",
  case_ids: "Zugeordnete Prüffälle",
  description: "Beschreibung",
  expected: "Soll-Ergebnis",
  selector: "Seitenelement",
  path: "Seitenpfad",
  status: "Status",
  overview: "Überblick",
  layout: "Aufbau und Gestaltung",
  improvements: "Verbesserungen",
  groups: "Inhaltsbereiche",
  overrides: "Einzelentscheidungen",
  findings: "Befunde",
  blockers: "Einschränkungen",
  action: "Entscheidung",
  reason: "Begründung",
  implementation: "Umsetzung",
  acceptance: "Spätere Abnahmekriterien",
  subject: "Betreff",
  next_action: "Nächster Schritt",
  page_index: "Seitenindex",
  evidence: "Bezug",
  resolution: "Behandlung",
  method: "Vorgehen",
  kind: "Art",
  id: "Kennung",
};

function arrayLabel(value: unknown, index: number): string {
  if (typeof value !== "object" || value === null) return String(index + 1);
  const fields = value as Record<string, unknown>;
  const description = [fields.description, fields.subject, fields.label, fields.name, fields.id, fields.action].find(
    (text): text is string => typeof text === "string" && text.length > 0,
  );
  return description ? `${index + 1} · ${description.slice(0, 120)}` : String(index + 1);
}

function entry(name: string, value: unknown, key: string): HTMLElement {
  if (typeof value !== "object" || value === null) {
    const text = document.createElement("p");
    text.textContent = `${name}: ${value === null ? "—" : typeof value === "string" ? value : (JSON.stringify(value) ?? "—")}`;
    return text;
  }
  const details = document.createElement("details");
  details.dataset.panelKey = key;
  const title = document.createElement("summary");
  title.textContent = `${name}${Array.isArray(value) ? ` (${value.length})` : ""}`;
  details.append(title);
  let rendered = false;
  details.addEventListener("toggle", () => {
    if (!details.open || rendered) return;
    rendered = true;
    const values: Array<[string, unknown]> = Array.isArray(value)
      ? value.map((item: unknown, index: number) => [arrayLabel(item, index), item])
      : Object.entries(value);
    for (const [label, item] of values) details.append(entry(labels[label] ?? label, item, `${key}/${label}`));
    if (!values.length) details.append(document.createTextNode("Keine Einträge."));
  });
  return details;
}

export function planningDocument(content: string, prefix: string): HTMLElement {
  const section = document.createElement("div");
  const plan: unknown = JSON.parse(content);
  if (typeof plan !== "object" || plan === null || Array.isArray(plan)) {
    section.textContent = content;
    return section;
  }
  for (const [key, value] of Object.entries(plan)) section.append(entry(labels[key] ?? key, value, `${prefix}/${key}`));
  return section;
}

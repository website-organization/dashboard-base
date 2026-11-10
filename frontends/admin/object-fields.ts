export function objectFields(fields: [string, string | number | boolean | null | undefined][]): HTMLDListElement {
  const list = document.createElement("dl");
  list.className = "object-fields";
  for (const [label, value] of fields) {
    const term = document.createElement("dt");
    term.textContent = label;
    const definition = document.createElement("dd");
    definition.textContent =
      value === null || value === undefined || value === "" ? "—" : typeof value === "boolean" ? (value ? "Ja" : "Nein") : String(value);
    list.append(term, definition);
  }
  return list;
}

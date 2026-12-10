import type { JobPhasePage } from "./generated/models/JobPhasePage";

export function jobPhasePageDetail(page: JobPhasePage, index: number): HTMLElement {
  const root = document.createElement("div");
  if (page.original_url && /^https?:\/\//u.test(page.original_url)) {
    const original = document.createElement("p");
    const link = document.createElement("a");
    link.textContent = page.original_url;
    link.href = page.original_url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    original.append("Original: ", link);
    root.append(original);
  }
  if (page.path) {
    const path = document.createElement("p");
    path.textContent = `Seitenpfad: ${page.path}`;
    root.append(path);
  }
  const metrics = document.createElement("dl");
  metrics.className = "job-work-metrics";
  for (const entry of page.details) {
    const name = document.createElement("dt");
    name.textContent = entry.label;
    const value = document.createElement("dd");
    value.textContent = entry.value;
    metrics.append(name, value);
  }
  root.append(metrics);
  for (const finding of page.findings) {
    const message = document.createElement("p");
    message.className = "job-build-reason";
    message.textContent = finding;
    root.append(message);
  }
  const files = document.createElement("details");
  files.dataset.panelKey = `work-page-${index}-${page.original_url ?? page.path ?? page.key}-files`;
  const label = document.createElement("summary");
  label.textContent = `${index === 0 ? "Originaldateiverweise" : "Zugeordnete Dateien"} · ${page.files.length}`;
  files.append(label);
  let listed = false;
  files.addEventListener("toggle", () => {
    if (!files.open || listed) return;
    listed = true;
    const list = document.createElement("ul");
    list.className = "job-work-files";
    for (const name of page.files) {
      const item = document.createElement("li");
      item.textContent = name;
      list.append(item);
    }
    files.append(list);
  });
  root.append(files);
  return root;
}

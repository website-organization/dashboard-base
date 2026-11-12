import type { E2ERunDetail } from "./generated/models/E2ERunDetail";
import { jobDate, jobDuration } from "./job-format";

export function e2eReportMetadata(run: E2ERunDetail): HTMLElement {
  const section = document.createElement("section");
  const start = document.createElement("p");
  start.textContent = run.started_at ? `Gestartet: ${jobDate(run.started_at)}` : "Ausführungsstart nicht aufgezeichnet.";
  const duration = document.createElement("p");
  duration.textContent =
    `${run.summary.completed_at ? "Gesamtdauer" : "Bisherige Gesamtdauer"}: ` +
    jobDuration(run.started_at ?? run.summary.requested_at, run.summary.completed_at ?? new Date().toISOString());
  const title = document.createElement("h3");
  title.textContent = "Geprüfte Softwareversionen";
  section.append(start, duration, title);
  const versions = run.software_versions ?? [];
  if (!versions.length) {
    const unknown = document.createElement("p");
    unknown.textContent = "Für diesen Lauf wurden keine Softwareversionen aufgezeichnet.";
    section.append(unknown);
    return section;
  }
  const names: Record<string, string> = {
    backend: "Dashboard-Backend",
    browser: "Browser-Prüfer",
    admin: "Admin",
    freelancer: "Freelancer",
    portal: "Kundenportal",
  };
  const list = document.createElement("dl");
  for (const version of versions) {
    const name = document.createElement("dt");
    name.textContent = names[version.component] ?? version.component;
    const description = document.createElement("dd");
    const code = document.createElement("code");
    code.textContent = version.release === "local" ? "Lokaler Entwicklungsstand" : version.release;
    description.append(code);
    list.append(name, description);
  }
  section.append(list);
  return section;
}

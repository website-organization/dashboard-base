import type { MockRunRecord } from "./generated/models/MockRunRecord";
import type { MockRunSiteRecord } from "./generated/models/MockRunSiteRecord";
import { mockLabel } from "./mock-run-labels";
import { mockStepReport } from "./mock-step-report";

function text(tag: "h3" | "h4" | "p" | "li" | "summary", content: string): HTMLElement {
  const node = document.createElement(tag);
  node.textContent = content;
  return node;
}

function legacyCaseChecks(site: MockRunSiteRecord): HTMLUListElement {
  const checks = document.createElement("ul");
  const results = [
    ["Rechnungs-PDF erzeugt", site.invoice_generated],
    ["Rechnungsversand gemockt", site.invoice_delivery === "MOCKED"],
    ["Testzahlung verarbeitet", site.payment === "MOCKED"],
    ["Erste Live-Version geprüft", site.initial_live],
    ["Portal-Änderung live geprüft", site.updated_live],
    [
      site.retirement_source_preserved ? "Vorschau entfernt; Livewebsite und Quelle erhalten" : "Vorschau und Quellordner entfernt",
      site.preview_retired,
    ],
    ["Ausgangszustand wiederhergestellt", site.reset_complete],
  ] as const;
  for (const [label, passed] of results) checks.append(text("li", `${passed ? "✓" : "○"} ${label}`));
  return checks;
}

function caseDetails(site: MockRunSiteRecord): HTMLElement {
  const section = document.createElement("section");
  section.append(text("h4", site.slug.replaceAll("-", "_")), text("p", mockLabel(site.stage)));
  if (site.step_evidence?.some((step) => step.status !== "NOT_RECORDED")) {
    section.append(mockStepReport(site.step_evidence, site.slug));
  } else {
    section.append(text("p", "Phasendauern wurden für diesen Lauf nicht aufgezeichnet."), legacyCaseChecks(site));
  }
  const checks = document.createElement("ul");
  for (const check of site.browser_checks) {
    checks.append(text("li", `Browser ${check.operation}: ${check.status}${check.error ? " · " + check.error : ""}`));
  }
  section.append(checks);
  const screenshots = document.createElement("div");
  screenshots.className = "mock-evidence";
  for (const proof of site.screenshots) {
    const link = document.createElement("a");
    link.href = proof.url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    link.textContent = proof.label;
    screenshots.append(link);
  }
  section.append(screenshots);
  return section;
}

export function renderMockRun(run: MockRunRecord, expanded: boolean): HTMLDetailsElement {
  const details = document.createElement("details");
  details.dataset.runId = run.id;
  details.open = expanded;
  const started = new Date(run.created_at).toLocaleString("de-DE");
  details.append(text("summary", `${started} · ${mockLabel(run.status)}`));
  details.append(text("p", `Aktueller Schritt: ${mockLabel(run.stage)}`));
  if (run.error) details.append(text("p", `Abbruchgrund: ${mockLabel(run.error)}`));
  if (run.status === "RESETTING" && run.reset_error)
    details.append(text("p", `Zurücksetzen wird erneut versucht: ${run.reset_error}. Der Lauf bleibt bis zur Bereinigung gesperrt.`));
  if (run.completed_at) details.append(text("p", `Beendet: ${new Date(run.completed_at).toLocaleString("de-DE")}`));
  const cases = document.createElement("div");
  cases.className = "mock-run-cases";
  cases.append(...run.cases.map(caseDetails));
  details.append(cases);
  details.append(text("h3", "Bereinigung"));
  details.append(run.cleanup_step ? mockStepReport([run.cleanup_step], run.id) : text("p", "Bereinigungszeit nicht aufgezeichnet."));
  return details;
}

import type { InteractiveTestRun } from "./generated/models/InteractiveTestRun";

export type InteractiveAction = "continue" | "cancel" | "cleanup";

const statuses: Record<InteractiveTestRun["status"], string> = {
  RUNNING: "Läuft",
  PAUSED: "Wartet auf Ihre Handlung",
  PASSED: "Bestanden",
  REJECTED: "Erwartete Ablehnung geprüft",
  FAILED: "Fehlgeschlagen",
  CANCELLED: "Abgebrochen",
  CLEANING: "Wird bereinigt",
};
const roles: Record<InteractiveTestRun["role"], string> = { ADMIN: "Admin", FREELANCER: "Mock-Freelancer", CUSTOMER: "Kunde", SYSTEM: "System" };

function paragraph(text: string): HTMLParagraphElement {
  const result = document.createElement("p");
  result.textContent = text;
  return result;
}

function link(text: string, href: string): HTMLAnchorElement {
  const result = document.createElement("a");
  result.textContent = text;
  result.href = href;
  result.target = "_blank";
  result.rel = "noopener noreferrer";
  return result;
}

export function interactiveRun(run: InteractiveTestRun, action: (run: InteractiveTestRun, action: InteractiveAction) => void): HTMLElement {
  const card = document.createElement("article");
  card.className = "interactive-run";
  card.dataset.runId = run.id;
  const heading = document.createElement("h3");
  heading.textContent = `${run.mode === "INTERACTIVE" ? "Interaktiv" : "Vollautomatisch"} · ${statuses[run.status]}`;
  const phase = paragraph(`${run.title} · ${roles[run.role]}`);
  phase.className = "interactive-phase";
  card.append(
    heading,
    paragraph(`Lauf ${run.id} · ${new Date(run.created_at).toLocaleString("de-DE")}`),
    phase,
    paragraph(`Abgeschlossene Adminänderungen: ${run.admin_changes} · Abgeschlossene Promptupdates: ${run.updates}`),
  );
  if (run.status === "PAUSED") card.append(paragraph("Bearbeiten Sie die Etappe in der jeweiligen Oberfläche oder verwenden Sie Play / Continue."));
  if (run.error || run.cleanup_error) card.append(paragraph(`Fehler: ${run.error ?? run.cleanup_error ?? ""}`));
  if (run.cleaned) card.append(paragraph("Eigene Testdaten und Veröffentlichungen bereinigt. Dieser Bericht bleibt erhalten."));
  else if (["PASSED", "REJECTED", "FAILED", "CANCELLED"].includes(run.status)) {
    card.append(paragraph("Testdaten bleiben zur Ansicht erhalten. Zum Entfernen bitte „Bereinigen“ wählen."));
  }
  const actions = document.createElement("div");
  actions.className = "interactive-actions";
  for (const [value, label, allowed] of [
    ["continue", "▶ Play / Continue", run.status === "PAUSED"],
    ["cancel", "Abbrechen", ["RUNNING", "PAUSED"].includes(run.status)],
    ["cleanup", "Bereinigen", !run.cleaned && run.status !== "CLEANING"],
  ] as const) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.id = `interactive-${value}-${run.id}`;
    button.disabled = !allowed;
    button.dataset.interactiveAllowed = String(allowed);
    button.addEventListener("click", () => action(run, value));
    actions.append(button);
  }
  card.append(actions, paragraph(`Mock-Freelancer: ${run.freelancer_username}`));
  if (run.customer_code) card.append(paragraph(`Kundenkennung für die manuelle Anmeldung: ${run.customer_code}`));
  const links = document.createElement("p");
  links.className = "interactive-actions";
  links.append(link("Originalseite", run.original_url), link("Test-Liveseite", run.live_url), link("Bericht herunterladen", run.report_url));
  if (run.customer_url)
    links.append(link("Adminprüfung öffnen", run.customer_url), link("Kundenportal öffnen", "https://kunden.bievjucs-websites.de/portal"));
  card.append(links);
  const details = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = `Ablauf, Zweige und Screenshots (${run.screenshots.length})`;
  const log = document.createElement("pre");
  log.textContent = JSON.stringify({ events: run.events, branches: run.branches }, null, 2);
  details.append(summary, log);
  const gallery = document.createElement("div");
  gallery.className = "interactive-gallery";
  for (const image of run.screenshots) {
    const entry = link(image.label, image.url);
    const picture = document.createElement("img");
    picture.src = image.url;
    picture.alt = image.label;
    picture.loading = "lazy";
    entry.append(picture);
    gallery.append(entry);
  }
  details.append(gallery);
  card.append(details);
  return card;
}

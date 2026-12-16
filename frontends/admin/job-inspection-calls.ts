import type { jobTimingDisplay } from "./job-timing-display";
import { planningDetails, planningText } from "./job-website-mapping";

function callText(value: unknown, fallback: string): string {
  if (value == null) return fallback;
  return typeof value === "string" ? value : (JSON.stringify(value, null, 2) ?? fallback);
}

function textPanel(parent: HTMLElement, label: string, value: string, key: string): void {
  const panel = planningDetails(label, key);
  let rendered = false;
  panel.addEventListener("toggle", () => {
    if (!panel.open || rendered) return;
    rendered = true;
    const text = document.createElement("pre");
    text.textContent = value;
    panel.append(text);
  });
  parent.append(panel);
}

export function jobInspectionCalls(
  parent: HTMLElement,
  value: unknown,
  key: string,
  timing: ReturnType<typeof jobTimingDisplay>,
  stage: string,
  template: string,
): void {
  const all = Array.isArray(value) ? (value as unknown[]) : [];
  const calls = all.filter(
    (raw) => raw && typeof raw === "object" && !Array.isArray(raw) && ((raw as Record<string, unknown>).inspection_stage ?? "CHECK") === stage,
  );
  const labels: Record<string, string> = {
    PLAN: "Prompt 1 · Prüfliste erstellen",
    CHECK: "Prompt 2 · Prüfen und zuordnen",
    RESULT: "Prompt 3 · Ergebnis formulieren",
  };
  const group = planningDetails(labels[stage] ?? "Prompt", `${key}-calls-${stage}`);
  group.className = "job-inspection-section";
  group.open = stage === "PLAN";
  const windows = calls as Record<string, unknown>[];
  const starts = windows
    .map((call) => call.started_at)
    .filter((value): value is string => typeof value === "string")
    .sort();
  const ends = windows
    .map((call) => call.finished_at)
    .filter((value): value is string => typeof value === "string")
    .sort();
  const clock = document.createElement("span");
  clock.className = "job-phase-timing";
  if (starts.length) {
    timing.bind(clock, {
      started_at: starts[0],
      finished_at: ends.length === calls.length ? ends.at(-1) : null,
    });
  } else clock.textContent = "Noch nicht gestartet";
  group.querySelector("summary")?.append(clock);
  let instructions = template;
  const first = calls[0] as Record<string, unknown> | undefined;
  if (typeof first?.prompt === "string") {
    try {
      const payload: unknown = JSON.parse(first.prompt);
      if (payload && typeof payload === "object" && "instructions" in payload && typeof payload.instructions === "string") {
        instructions = payload.instructions;
      }
    } catch {
      instructions = template;
    }
  }
  group.append(planningText(instructions));
  if (!calls.length) group.append(planningText("Noch nicht gestartet. Der genaue Auftrag mit den benötigten Daten erscheint beim Start."));
  for (const [index, raw] of calls.entries()) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) continue;
    const call = raw as Record<string, unknown>;
    const state = call.status === "COMPLETED" ? "Antwort erhalten" : call.status === "FAILED" ? "Fehlgeschlagen" : "Läuft";
    const identifier = `${key}-call-${callText(call.id, String(index))}`;
    const label = typeof call.label === "string" ? call.label : "Modellaufruf";
    const page = typeof call.page === "string" ? ` · ${call.page}` : "";
    const entry = planningDetails(`Aufruf ${index + 1} · ${label}${page} · ${state}`, identifier);
    entry.className = "job-inspection-call";
    entry.dataset.status = callText(call.status, "RUNNING");
    entry.append(planningText(`Codex App Server · ${callText(call.model, "—")} · Denkaufwand: ${callText(call.reasoning_effort, "—")}`));
    const duration = document.createElement("p");
    timing.bind(duration, {
      started_at: typeof call.started_at === "string" ? call.started_at : null,
      finished_at: typeof call.finished_at === "string" ? call.finished_at : null,
    });
    entry.append(duration);
    textPanel(entry, "Modellprompt · exakt gesendet", callText(call.request, "Der Modellauftrag wird vorbereitet."), identifier + "-request");
    textPanel(entry, "Vollständige Eingabedaten", callText(call.prompt, "Nicht protokolliert."), identifier + "-prompt");
    textPanel(entry, "Antwortschema", callText(call.schema, "Nicht protokolliert."), identifier + "-schema");
    if (Array.isArray(call.images) && call.images.length) {
      textPanel(entry, "Bildreferenzen", JSON.stringify(call.images, null, 2), identifier + "-images");
    }
    textPanel(entry, "Modellantwort · vollständig", callText(call.output, "Noch keine abschließende Antwort."), identifier + "-output");
    if (typeof call.error === "string") textPanel(entry, "Fehler", call.error, identifier + "-error");
    group.append(entry);
  }
  parent.append(group);
}

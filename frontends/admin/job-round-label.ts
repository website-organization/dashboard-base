import type { JobAcceptanceSummaryRoundsInner } from "./generated/models/JobAcceptanceSummaryRoundsInner";

const labels = {
  PENDING: "Ausstehend",
  RUNNING: "Läuft",
  PASSED: "Bestanden",
  FAILED: "Mit Befunden",
  BLOCKED: "Nicht ausführbar",
  UNKNOWN: "Daten nicht überliefert",
};

export function jobRoundLabel(round: JobAcceptanceSummaryRoundsInner): string {
  return `Schleife ${round.number} · ${labels[round.status]}`;
}

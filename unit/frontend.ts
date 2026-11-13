import { strict as assert } from "node:assert";
import { performance } from "node:perf_hooks";
import { clientBodies, clientResponses } from "./transport";
import { frontendFormatting, calendarRanges } from "./formatting";
import { websiteDeadlines, jobTimes, healthDescriptions } from "./time-values";
import { uploadBoundaries } from "./upload-values";
import { paymentDescriptions, customerStageRules } from "./business-values";
import { tableStateIsolation, tableStateRecovery } from "./table-state";
import { liveLeadMeasurement, liveLeadProgressFiles } from "./lead-progress";
import { softwareReleaseValues, softwareVersionSnapshots } from "./software-versions";
import { browserFailureCodes } from "./browser-failure";
import { browserVideoContract } from "./browser-video-contract";
import { websiteFileScope } from "./website-scope";
import { interactiveUpdateCycles } from "./interactive-updates";

const checks: { name: string; status: "PASSED" | "FAILED"; duration_ms: number; message: string | null }[] = [];

export async function example(name: string, operation: () => void | Promise<void>): Promise<void> {
  const started = performance.now();
  try {
    await operation();
    checks.push({ name, status: "PASSED", duration_ms: Math.round(performance.now() - started), message: null });
  } catch (error) {
    checks.push({
      name,
      status: "FAILED",
      duration_ms: Math.round(performance.now() - started),
      message: error instanceof Error ? (error.stack ?? error.message) : String(error),
    });
  }
}

const scenarios: Record<string, () => Promise<void>> = {
  "client-bodies": clientBodies,
  "client-responses": clientResponses,
  "frontend-formatting": frontendFormatting,
  "calendar-ranges": calendarRanges,
  "website-deadlines": websiteDeadlines,
  "job-times": jobTimes,
  "health-descriptions": healthDescriptions,
  "upload-boundaries": uploadBoundaries,
  "payment-descriptions": paymentDescriptions,
  "customer-stage-rules": customerStageRules,
  "table-state-isolation": tableStateIsolation,
  "table-state-recovery": tableStateRecovery,
  "live-lead-measurement": liveLeadMeasurement,
  "live-lead-progress-files": liveLeadProgressFiles,
  "software-release-values": softwareReleaseValues,
  "software-version-snapshots": softwareVersionSnapshots,
  "browser-failure-codes": browserFailureCodes,
  "browser-video-contract": browserVideoContract,
  "website-file-scope": websiteFileScope,
  "interactive-update-cycles": interactiveUpdateCycles,
};
const selected = process.argv[2];
assert(Object.hasOwn(scenarios, selected), "Unbekannte Frontend-Prüfung");
await scenarios[selected]();
process.stdout.write(
  JSON.stringify({ status: checks.length && checks.every((check) => check.status === "PASSED") ? "PASSED" : "FAILED", cases: checks }),
);

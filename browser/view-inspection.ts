import { chromium } from "playwright";
import type { Browser } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import { iterationContext } from "./iteration-context.js";
import type { IterationTask } from "./iteration-protocol.js";
import { IterationArtifacts } from "./iteration-artifacts.js";
import { writeLeadProgress } from "./lead-progress.js";
import type { WalkEvent } from "./view-capture.js";
import { walkPage } from "./view-walk.js";
import type { InspectionDiagnostic } from "./inspection-diagnostics.js";

export interface WalkPayload {
  scope: "WALK";
  width: 1440 | 390;
  path: string;
}

export async function inspectView(task: IterationTask, payload: WalkPayload, directory: string) {
  const started_at = new Date().toISOString();
  const identity = { id: task.id, build_id: task.build_id, round: task.round, path: payload.path, width: payload.width };
  const events: WalkEvent[] = [];
  const diagnostics: InspectionDiagnostic[] = [];
  const artifacts = new IterationArtifacts(directory, task.id);
  let browser: Browser | undefined;
  let ended = false;
  let timer: ReturnType<typeof setTimeout> | undefined;
  let stop = "bottom";
  let error: string | null = null;
  await writeLeadProgress(directory, task.id, { id: task.id, started_at });
  async function run() {
    const launched = await chromium.launch(browserLaunchOptions());
    if (ended) {
      await launched.close();
      return;
    }
    browser = launched;
    const { context } = await iterationContext(browser, task, payload.width, [], [], undefined, diagnostics);
    const page = await context.newPage();
    const result = await walkPage(page, events, artifacts, payload.width, new URL(payload.path, task.origin + "/").href);
    if (!ended) stop = result;
  }
  try {
    await Promise.race([
      run(),
      new Promise<void>((resolve) => {
        timer = setTimeout(
          () => {
            stop = "time_limit";
            resolve();
          },
          Math.max(0, Date.parse(started_at) + 180_000 - Date.now()),
        );
      }),
    ]);
  } catch (cause) {
    error = String(cause).split("\n")[0].slice(0, 500);
    stop = "error";
  } finally {
    ended = true;
    clearTimeout(timer);
  }
  const receipt = {
    ...identity,
    started_at,
    finished_at: new Date().toISOString(),
    stop,
    error,
    events: [...events],
    diagnostics: diagnostics.slice(0, 24).map((item) => ({ ...item, message: item.message.slice(0, 400), url: item.url.slice(0, 500) })),
  };
  await browser?.close();
  return receipt;
}

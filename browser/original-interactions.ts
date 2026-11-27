import { createHash } from "node:crypto";
import type { Page } from "playwright";
import { originalDom } from "./original-dom.js";
import { interactionTargets, performOriginalInteraction, type OriginalInteractionAction } from "./original-interaction-targets.js";
import type { OriginalDom, OriginalAuditView } from "./original-types.js";

export interface OriginalInteractionState {
  actions: OriginalInteractionAction[];
  before_sha256: string;
  after_sha256: string | null;
  status: "CAPTURED" | "UNAVAILABLE";
  document: OriginalDom | null;
  url: string;
  error: string | null;
  request_start: number;
  request_end: number;
}

export interface OriginalInteractionResume {
  previous_sha256: string;
  continuation: OriginalInteractionAction[][];
  observed: string[];
  queued: string[];
  omitted: number;
}

export interface OriginalInteractions {
  previous_sha256: string | null;
  continuation: OriginalInteractionAction[][];
  observed: string[];
  queued: string[];
  omitted: number;
  policy: 1;
  complete: boolean;
  states: OriginalInteractionState[];
  pending: number;
  limitations: string[];
}

const digest = (value: unknown): string => createHash("sha256").update(JSON.stringify(value)).digest("hex");

function documentDifference(document: OriginalDom, baseline: OriginalDom): OriginalDom {
  const added = <T>(current: T[], original: T[]): T[] => {
    const known = new Set(original.map((entry) => JSON.stringify(entry)));
    return current.filter((entry) => !known.has(JSON.stringify(entry)));
  };
  return {
    title: document.title,
    language: document.language,
    texts: added(document.texts, baseline.texts),
    links: added(document.links, baseline.links),
    media: added(document.media, baseline.media),
    controls: added(document.controls, baseline.controls),
    frames: added(document.frames, baseline.frames),
  };
}

export async function originalInteractions(
  page: Page,
  requests: OriginalAuditView["requests"],
  resume?: OriginalInteractionResume,
): Promise<OriginalInteractions> {
  const initialUrl = page.url();
  await page.goto(initialUrl, { waitUntil: "load", timeout: 15000 });
  const baseline = await originalDom(page, true);
  const result: OriginalInteractions = {
    policy: 1,
    complete: false,
    states: [],
    pending: 0,
    limitations: ["ARCHIVED_READ_ONLY_INTERACTIONS"],
    previous_sha256: resume?.previous_sha256 ?? null,
    continuation: [],
    observed: [],
    queued: [],
    omitted: 0,
  };
  const queue = resume?.continuation ?? (await interactionTargets(page)).map((action) => [action]);
  const queued = new Set(resume?.queued ?? queue.map((actions) => digest(actions)));
  const observed = new Set<string>(resume?.observed ?? [digest({ url: initialUrl, document: baseline, targets: await interactionTargets(page) })]);
  let omitted = resume?.omitted ?? 0;
  const deadline = Date.now() + 25000;
  while (queue.length && result.states.length < 96 && Date.now() < deadline) {
    const actions = queue.shift();
    if (!actions) break;
    const state: OriginalInteractionState = {
      actions,
      before_sha256: digest(baseline),
      after_sha256: null,
      status: "UNAVAILABLE",
      document: null,
      url: initialUrl,
      error: null,
      request_start: requests.length,
      request_end: requests.length,
    };
    try {
      await page.goto(initialUrl, { waitUntil: "load", timeout: 15000 });
      const stateActions = actions.slice(0, -1);
      for (const action of stateActions) await performOriginalInteraction(page, action);
      state.before_sha256 = digest(await originalDom(page, true));
      const action = actions.at(-1);
      if (!action) throw new Error("ORIGINAL_INTERACTION_ACTION_MISSING");
      await performOriginalInteraction(page, action);
      const document = await originalDom(page, true);
      state.after_sha256 = digest(document);
      state.document = documentDifference(document, baseline);
      state.url = page.url();
      state.status = "CAPTURED";
      const signature = digest({ url: state.url, document, targets: await interactionTargets(page) });
      if (!observed.has(signature)) {
        observed.add(signature);
        for (const next of await interactionTargets(page)) {
          const sequence = [...actions, next];
          const key = digest({ signature, next });
          if (!queued.has(key)) {
            queued.add(key);
            if (sequence.length <= 8) queue.push(sequence);
            else omitted++;
          }
        }
      }
    } catch (error) {
      state.error = (error instanceof Error ? error.message : "ORIGINAL_INTERACTION_UNAVAILABLE").slice(0, 1000);
    }
    state.request_end = requests.length;
    if (Buffer.byteLength(JSON.stringify(state)) > 524288) {
      state.document = null;
      state.status = "UNAVAILABLE";
      state.error = "ORIGINAL_INTERACTION_DOCUMENT_LIMIT";
      omitted++;
    }
    result.states.push(state);
    if (Buffer.byteLength(JSON.stringify(result)) > 1048576) break;
  }
  if (requests.length >= 4096) {
    omitted++;
    result.limitations.push("ORIGINAL_REQUEST_LIMIT");
  }
  result.continuation = queue;
  result.observed = [...observed];
  result.queued = [...queued];
  result.omitted = omitted;
  result.pending = queue.length + omitted;
  result.complete = result.pending === 0;
  if (!result.complete) result.limitations.push("ORIGINAL_INTERACTION_SCOPE_NOT_EXHAUSTED");
  await page.goto(initialUrl, { waitUntil: "load", timeout: 15000 });
  return result;
}

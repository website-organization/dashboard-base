import { originalInteractions, type OriginalInteractionResume, type OriginalInteractions } from "./original-interactions.js";
import { chromium } from "playwright";
import { browserLaunchOptions } from "./launch.js";
import { functionContext } from "./function-context.js";
import type { SourceFunctionTask } from "./function-task.js";
import { record, string } from "./function-values.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import { fullPageReference } from "./full-page-reference.js";
import { waitPresentationReady } from "./presentation-ready.js";

interface ReferenceTask {
  kind: "update-reference";
  id: string;
  build_id: number;
  slug: string;
  origin: string;
  authorization: string;
  path: string;
  source_tree: string;
  expires_at: string;
  interaction_resume?: Record<string, OriginalInteractionResume>;
}

export function updateReferenceTask(value: unknown, id: string): ReferenceTask {
  const task = record(value);
  if (
    Object.keys(task)
      .filter((key) => key !== "interaction_resume")
      .sort()
      .join() !== "authorization,build_id,expires_at,id,kind,origin,path,slug,source_tree"
  )
    throw new Error("REFERENCE_TASK_FIELDS");
  if (task.kind !== "update-reference" || task.id !== id || !/^[a-f0-9]{32}$/.test(id)) throw new Error("REFERENCE_TASK_ID");
  if (typeof task.build_id !== "number" || !Number.isSafeInteger(task.build_id) || task.build_id < 1) throw new Error("REFERENCE_TASK_BUILD");
  if (!string(task.slug, 63) || !/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(task.slug)) throw new Error("REFERENCE_TASK_SLUG");
  if (task.origin !== `https://vorschau.${task.slug}.bievjucs-websites.de`) throw new Error("REFERENCE_TASK_ORIGIN");
  if (!string(task.path, 150) || !/^[A-Za-z0-9][A-Za-z0-9_./-]*\.html$/.test(task.path) || task.path.split("/").includes(".."))
    throw new Error("REFERENCE_TASK_PATH");
  if (!string(task.source_tree, 40) || !/^[a-f0-9]{40}$/.test(task.source_tree)) throw new Error("REFERENCE_TASK_TREE");
  if (!string(task.authorization, 2000) || !/^Health [A-Za-z0-9_.-]+$/.test(task.authorization)) throw new Error("REFERENCE_TASK_AUTHORIZATION");
  if (!string(task.expires_at, 100)) throw new Error("REFERENCE_TASK_EXPIRY");
  const expiry = Date.parse(task.expires_at);
  if (!Number.isFinite(expiry) || expiry <= Date.now() || expiry > Date.now() + 90_000) throw new Error("REFERENCE_TASK_EXPIRED");
  return task as unknown as ReferenceTask;
}

export async function executeUpdateReference(task: ReferenceTask, directory: string): Promise<unknown> {
  const browser = await chromium.launch(browserLaunchOptions());
  const artifacts = new PanoramaArtifacts(directory, task.id);
  const views: {
    width: number;
    height: number;
    html: string;
    image: Awaited<ReturnType<PanoramaArtifacts["write"]>>;
    interactions: OriginalInteractions;
  }[] = [];
  let error: string | null = null;
  try {
    for (const width of [1440, 390]) {
      if (Date.parse(task.expires_at) <= Date.now()) throw new Error("REFERENCE_TASK_EXPIRED");
      const contextTask: SourceFunctionTask = { ...task, kind: "source-functions", page_index: 0, payload_sha256: "0".repeat(64) };
      const context = await functionContext(browser, contextTask, width, [], new Map());
      try {
        const page = await context.newPage();
        const destination = new URL(task.path, task.origin + "/").href;
        const response = await page.goto(destination);
        if (response?.status() !== 200 || page.url() !== destination) throw new Error("REFERENCE_PAGE_UNAVAILABLE");
        await waitPresentationReady(page);
        await page.evaluate(async () => {
          await document.fonts.ready;
          scrollTo(0, 0);
        });
        const reference = await fullPageReference(page);
        const html = await page.content();
        if (Buffer.byteLength(html) > 1_048_576) throw new Error("REFERENCE_DOCUMENT_LIMIT");
        const image = await artifacts.write(width, reference.content);
        const interactions = await originalInteractions(page, [], task.interaction_resume?.[String(width)]);
        views.push({ width, height: reference.height, html, image, interactions });
      } finally {
        await context.close();
      }
    }
  } catch (failure) {
    error = failure instanceof Error && /^REFERENCE_[A-Z_]+$/.test(failure.message) ? failure.message : "REFERENCE_CAPTURE_FAILED";
  } finally {
    await browser.close();
  }
  return {
    id: task.id,
    path: task.path,
    source_tree: task.source_tree,
    checked_at: new Date().toISOString(),
    status: error ? "FAILED" : "PASSED",
    error,
    views,
  };
}

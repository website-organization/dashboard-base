import { chromium, devices, type Browser } from "playwright";
import { lstat } from "node:fs/promises";
import { join } from "node:path";
import { browserLaunchOptions } from "./launch.js";
import { originalFile, originalResources } from "./original-task.js";
import { originalReference } from "./original-reference.js";
import { originalInteractions } from "./original-interactions.js";
import { originalFunctionIntents } from "./original-function-intents.js";
import { originalDom } from "./original-dom.js";
import { originalNetwork } from "./original-network.js";
import { originalClose, originalNavigation, originalRenderError } from "./original-navigation.js";
import { originalPanorama } from "./original-panorama.js";
import { originalBooklet } from "./original-booklet.js";
import { originalModel } from "./original-model.js";
import { originalSlider } from "./original-slider.js";
import { originalLightbox } from "./original-lightbox.js";
import { originalCatalog } from "./original-catalog.js";
import { originalMapMenus } from "./original-map-menus.js";
import { PanoramaArtifacts } from "./panorama-artifacts.js";
import type { OriginalAuditPayload, OriginalAuditProof, OriginalAuditTask, OriginalAuditView } from "./original-types.js";

export async function executeOriginalAudit(
  task: OriginalAuditTask,
  payload: OriginalAuditPayload,
  requests: string,
  responses: string,
  owner: number,
): Promise<OriginalAuditProof> {
  const proof: OriginalAuditProof = {
    id: task.id,
    build_id: task.build_id,
    page_index: task.page_index,
    source_sha256: payload.source_sha256,
    manifest_sha256: payload.manifest_sha256,
    document_sha256: payload.document_sha256,
    checked_at: new Date().toISOString(),
    status: "FAILED",
    views: [],
    error: null,
    diagnostic: null,
  };
  let browser: Browser | undefined;
  let expired = false;
  const timeout = setTimeout(
    () => {
      expired = true;
      if (browser) void originalClose(browser);
    },
    payload.booklet_pages ? 600_000 : payload.models ? 210_000 : 120_000,
  );
  try {
    const directory = join(requests, payload.archive_id + ".original");
    const attributes = await lstat(directory);
    if (!attributes.isDirectory() || attributes.isSymbolicLink() || attributes.uid !== owner || (attributes.mode & 0o777) !== 0o750)
      throw new Error("ORIGINAL_ARCHIVE_DIRECTORY");
    const content = await originalFile(join(directory, "index.json"), owner, 4_194_304, payload.manifest_sha256);
    const resources = originalResources(JSON.parse(content.toString("utf8")) as unknown, payload.source_sha256, payload.models);
    const artifacts = new PanoramaArtifacts(responses, task.id);
    const args = ["--force-webrtc-ip-handling-policy=disable_non_proxied_udp"];
    if (payload.models) args.push("--enable-unsafe-swiftshader", "--use-angle=swiftshader");
    browser = await chromium.launch({ ...browserLaunchOptions(), args });
    for (const width of [1440, 390]) {
      if (Date.parse(task.expires_at) <= Date.now() + 90_000) throw new Error("ORIGINAL_TASK_EXPIRED");
      const context = await browser.newContext({
        viewport: { width, height: 1000 },
        isMobile: width === 390,
        hasTouch: width === 390,
        ...(payload.booklet_pages && width === 390 ? { userAgent: devices["Pixel 7"].userAgent } : {}),
        serviceWorkers: "block",
        acceptDownloads: false,
        proxy: { server: "http://127.0.0.1:9" },
      });
      const requests: OriginalAuditView["requests"] = [];
      const page = await context.newPage();
      try {
        const errors: string[] = [];
        await originalNetwork(context, payload, resources, directory, owner, requests);
        page.on("pageerror", (error) => errors.push("ORIGINAL_SCRIPT_ERROR: " + error.message.slice(0, 400)));
        await originalNavigation(page, payload.map_frame_url ?? payload.url, errors);
        await page.waitForLoadState("networkidle", { timeout: 5000 }).catch(() => errors.push("ORIGINAL_REQUESTS_NOT_SETTLED"));
        await page.evaluate(async () => {
          await document.fonts.ready;
          for (let top = 0; top < document.documentElement.scrollHeight; top += innerHeight) {
            scrollTo(0, top);
            await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
          }
          scrollTo(0, 0);
        });
        const capturedDocument = await originalDom(page, false, payload.capture_scope === "FUNCTION_INTENT");
        let fullHeight = 1000;
        let fullWidth = width;
        const screenshot = async () => {
          const reference = await originalReference(page, errors, payload.capture_scope === "FUNCTION_INTENT");
          fullHeight = reference.height;
          fullWidth = reference.width;
          return artifacts.write(width, reference.content, 4_194_304);
        };
        let initial = payload.models || payload.booklet_pages ? null : await screenshot();
        const intentOnly = payload.capture_scope === "FUNCTION_INTENT";
        const interactions = intentOnly
          ? originalFunctionIntents(capturedDocument)
          : payload.models || payload.booklet_pages || payload.map_frame_url
            ? undefined
            : await originalInteractions(page, requests, payload.interaction_resume?.[String(width)]);
        const panorama = intentOnly ? undefined : await originalPanorama(page, width);
        const slider = intentOnly ? undefined : await originalSlider(page, requests);
        const lightbox = intentOnly ? undefined : await originalLightbox(page, requests);
        const catalog = intentOnly ? undefined : await originalCatalog(page, payload, requests);
        const model = payload.models && (await originalModel(page, width, payload.models, requests, artifacts));
        const booklet =
          payload.booklet_pages &&
          (await originalBooklet(page, width, payload.booklet_pages, payload.booklet_actions ?? [], async () => {
            initial = await screenshot();
          }));
        proof.views.push({
          width,
          document: capturedDocument,
          ...(interactions ? { interactions } : {}),
          requests,
          errors: [...new Set(errors)],
          screenshot: initial ?? (await screenshot()),
          full_height: fullHeight,
          full_width: fullWidth,
          ...(panorama ? { panorama } : {}),
          ...(slider ? { slider } : {}),
          ...(lightbox ? { lightbox } : {}),
          ...(catalog ? { catalog } : {}),
          ...(payload.map_frame_url ? { map_menus: await originalMapMenus(page) } : {}),
          ...(booklet ? { booklet } : {}),
          ...(model ? { model } : {}),
        });
      } catch (error) {
        throw await originalRenderError(page, error, width, requests);
      } finally {
        await originalClose(context);
      }
    }
    proof.status = "CAPTURED";
  } catch (error) {
    const message = error instanceof Error ? error.message : "";
    proof.error = expired ? "ORIGINAL_AUDIT_TIMEOUT" : (message.match(/\bORIGINAL_[A-Z_]{1,60}\b/u)?.[0] ?? "ORIGINAL_RENDER_FAILED");
    proof.diagnostic = message.slice(0, 2000);
  } finally {
    clearTimeout(timeout);
    if (browser) await originalClose(browser);
    proof.checked_at = new Date().toISOString();
  }
  return proof;
}

import { checkNavigationTitle, type NavigationTitle } from "./navigation-title.js";
import type { Page } from "playwright";
import { inspectFunctionPage } from "./function-context.js";
import { checkOriginalMedia, type FunctionMedia } from "./function-media.js";
import { checkNavigationRestoration } from "./navigation-restoration.js";
import { disclosedOriginalText } from "./information-disclosures.js";

export interface FunctionInformation {
  paths: string[];
  aliases?: string[];
  navigation_title?: NavigationTitle;
  navigation_mounts?: string[];
  texts: string[];
  media: FunctionMedia[];
}

export class OriginalInformationFailure extends Error {
  constructor(readonly findings: string[]) {
    super("FUNCTION_INFORMATION_CHECK_FAILED");
  }
}

export async function checkOriginalInformation(
  page: Page,
  origin: string,
  information: FunctionInformation,
  images: Map<string, string>,
): Promise<void> {
  const visible: string[] = [];
  const media = new Set<string>();
  const failures: string[] = [];
  const check = async (path: string, name: string, action: () => Promise<void>): Promise<void> => {
    try {
      await action();
    } catch (error) {
      const reason = error instanceof Error ? error.message : "FUNCTION_INFORMATION_CHECK_FAILED";
      failures.push(`${path}: ${name}: ${reason}`.slice(0, 2000));
    }
  };
  for (const path of information.paths) {
    const destination = new URL(path, origin + "/").href;
    let loaded = false;
    await check(path, "navigation", async () => {
      const response = await page.goto(destination);
      if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_INFORMATION_PAGE_UNAVAILABLE");
      loaded = true;
    });
    if (!loaded) continue;
    await check(path, "presentation", async () => {
      const checks = await inspectFunctionPage(page);
      if (Object.values(checks).some((status) => status !== "PASSED")) throw new Error("FUNCTION_INFORMATION_PRESENTATION_FAILED");
    });
    const title = information.navigation_title;
    if (title?.path === path) await check(path, "title", async () => checkNavigationTitle(page, title));
    await check(path, "text", async () => {
      visible.push(await disclosedOriginalText(page));
    });
    await check(path, "media", async () => {
      const mediaFailures: string[] = [];
      for (const digest of await checkOriginalMedia(page, information.media, images, mediaFailures)) media.add(digest);
      failures.push(...mediaFailures.map((failure) => `${path}: ${failure}`));
    });
    const mounts = information.navigation_mounts;
    if (mounts?.length) await check(path, "restoration", async () => checkNavigationRestoration(page, mounts));
  }
  const normalize = (text: string): string => text.normalize("NFKC").replace(/\s+/gu, " ").trim();
  const content = normalize(visible.join(" "));
  for (const [index, text] of information.texts.entries()) {
    if (!content.includes(normalize(text))) failures.push(`FUNCTION_INFORMATION_MISSING: text[${index}]: ${text.slice(0, 500)}`);
  }
  for (const image of information.media) {
    if (!media.has(image.sha256)) failures.push(`FUNCTION_ORIGINAL_IMAGE_MISSING: ${image.sha256}`);
  }
  if (failures.length) throw new OriginalInformationFailure(failures);
}

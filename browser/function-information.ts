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

export async function checkOriginalInformation(
  page: Page,
  origin: string,
  information: FunctionInformation,
  images: Map<string, string>,
): Promise<void> {
  const visible: string[] = [];
  const media = new Set<string>();
  for (const path of information.paths) {
    const destination = new URL(path, origin + "/").href;
    const response = await page.goto(destination);
    if (response?.status() !== 200 || page.url() !== destination) throw new Error("FUNCTION_INFORMATION_PAGE_UNAVAILABLE");
    const checks = await inspectFunctionPage(page);
    if (Object.values(checks).some((status) => status !== "PASSED")) throw new Error("FUNCTION_INFORMATION_PRESENTATION_FAILED");
    if (information.navigation_title?.path === path) await checkNavigationTitle(page, information.navigation_title);
    visible.push(await disclosedOriginalText(page));
    for (const digest of await checkOriginalMedia(page, information.media, images)) media.add(digest);
    if (information.navigation_mounts?.length) await checkNavigationRestoration(page, information.navigation_mounts);
  }
  const normalize = (text: string): string => text.normalize("NFKC").replace(/\s+/gu, " ").trim();
  const content = normalize(visible.join(" "));
  if (information.texts.some((text) => !content.includes(normalize(text)))) throw new Error("FUNCTION_INFORMATION_MISSING");
  if (information.media.some((image) => !media.has(image.sha256))) throw new Error("FUNCTION_ORIGINAL_IMAGE_MISSING");
}

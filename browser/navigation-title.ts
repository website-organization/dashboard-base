import type { Page } from "playwright";
import { record, string } from "./function-values.js";

export interface NavigationTitle {
  text: string;
  path: string;
  mount: string;
}

export function navigationMount(value: unknown): value is string {
  return string(value, 90) && /^\[data-source-interaction-root="source-interaction-[a-f0-9]{16}"\]$/u.test(value);
}

export function navigationTitle(value: unknown, path: string): NavigationTitle {
  const row = record(value);
  if (Object.keys(row).sort().join() !== "mount,path,text" || row.path !== path || !string(row.text, 1000) || !navigationMount(row.mount))
    throw new Error("FUNCTION_NAVIGATION_TITLE_CONTRACT");
  return { text: row.text, path, mount: row.mount };
}

export async function checkNavigationTitle(page: Page, expected: NavigationTitle): Promise<void> {
  const correct = await page.evaluate(({ mount, text }) => {
    const root = document.querySelector(mount);
    const title = root?.previousElementSibling;
    const normalize = (value: string) => value.normalize("NFKC").replace(/\s+/gu, " ").trim();
    if (!(title instanceof HTMLElement) || !title.hasAttribute("data-original-navigation-title") || normalize(title.innerText) !== normalize(text))
      return false;
    const box = title.getBoundingClientRect();
    return box.width > 0 && box.height > 0 && title.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  }, expected);
  if (!correct) throw new Error("FUNCTION_NAVIGATION_TITLE_MISSING");
}

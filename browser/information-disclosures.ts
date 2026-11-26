import type { Page } from "playwright";
import { originalVisibleText } from "./information-text.js";
import { inspectFunctionPage } from "./function-context.js";

export async function disclosedOriginalText(page: Page): Promise<string> {
  const texts = [await originalVisibleText(page)];
  const controls = page.locator('button[aria-expanded="false"][aria-controls], details:not([open]) > summary');
  const count = await controls.count();
  if (count > 128) throw new Error("FUNCTION_INFORMATION_DISCLOSURE_LIMIT");
  for (let index = 0; index < count; index += 1) {
    const control = await controls.nth(index).elementHandle();
    if (!control || !(await control.isVisible())) continue;
    const safe = await control.evaluate((node) => {
      if (node instanceof HTMLButtonElement && node.form && node.type === "submit") return false;
      if (node.tagName === "SUMMARY") return node.parentElement instanceof HTMLDetailsElement;
      const targets = node.getAttribute("aria-controls")?.trim().split(/\s+/u) ?? [];
      return targets.length > 0 && targets.every((target) => document.getElementById(target) !== null);
    });
    if (!safe) continue;
    await control.click();
    const opened = await control.evaluate((node) =>
      node.parentElement instanceof HTMLDetailsElement ? node.parentElement.open : node.getAttribute("aria-expanded") === "true",
    );
    if (!opened) throw new Error("FUNCTION_INFORMATION_DISCLOSURE_FAILED");
    const checks = await inspectFunctionPage(page);
    if (Object.values(checks).some((status) => status !== "PASSED")) throw new Error("FUNCTION_INFORMATION_PRESENTATION_FAILED");
    texts.push(await originalVisibleText(page));
    await control.click();
    const closed = await control.evaluate((node) =>
      node.parentElement instanceof HTMLDetailsElement ? !node.parentElement.open : node.getAttribute("aria-expanded") === "false",
    );
    if (!closed) throw new Error("FUNCTION_INFORMATION_DISCLOSURE_FAILED");
  }
  return texts.join("\n");
}

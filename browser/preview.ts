import assert from "node:assert/strict";
import type { Browser, Page } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { currentVersion } from "./portal.js";
import { checkedPage, login, screenshot, taskContext } from "./session.js";

async function websiteFunctions(page: Page, task: BrowserTask): Promise<void> {
  const origin = new URL(page.url()).origin;
  const links = await page.locator("nav a").evaluateAll((items) => items.map((item) => (item as HTMLAnchorElement).href));
  assert.ok(links.length >= 4, "NAVIGATION_MISSING");
  const destinations = [...new Set(links)].filter((url) => new URL(url).origin === origin);
  assert.ok(destinations.length >= 4, "INTERNAL_PAGES_MISSING");
  for (const destination of destinations) {
    const response = await page.goto(destination);
    assert.equal(response?.status(), 200, "NAVIGATION_FAILED");
    assert.ok(await page.locator("h1").count(), "PAGE_HEADING_MISSING");
    assert.ok(await page.evaluate(() => [...document.images].every((image) => image.complete && image.naturalWidth > 0)), "IMAGE_FAILED");
    const calculator = page.locator('form:has(input[name="hours"])');
    if (await calculator.count()) {
      await calculator.locator('[name="hours"]').fill("3");
      await calculator.locator('[name="extra"]').check();
      await calculator.getByRole("button").click();
      const expected = task.slug.endsWith("01") ? 205 : 115;
      await page.waitForFunction(
        (amount) => [...document.querySelectorAll("output")].some((output) => output.textContent?.includes(String(amount))),
        expected,
      );
    }
    const contact = page.locator('form:has(textarea[name="message"])');
    if (await contact.count()) {
      await contact.locator('[name="name"]').fill("Kontrollierter Test");
      await contact.locator('[name="email"]').fill("test@example.invalid");
      await contact.locator('[name="message"]').fill("Lokale Funktionsprüfung ohne Versand.");
      await contact.getByRole("button").click();
      await page.getByText(/Kontrollierter Test.*lokal/).waitFor();
    }
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "PAGE_OVERFLOW");
  }
  await page.goto(origin + "/");
}

export async function inspectPreview(browser: Browser, task: BrowserTask, proof: BrowserProof): Promise<void> {
  for (const mobile of [false, true]) {
    const context = await taskContext(browser, task, mobile);
    const errors: string[] = [];
    try {
      const page = await checkedPage(context, errors);
      await login(page, task);
      await currentVersion(page, task);
      const button = page.locator("#preview-button");
      await button.waitFor();
      await page.waitForFunction(() => document.querySelector("#preview-button")?.getAttribute("aria-disabled") === "false");
      const [preview] = await Promise.all([context.waitForEvent("page"), button.click()]);
      await preview.waitForURL(`https://vorschau.${task.slug}.bievjucs-websites.de/`);
      await preview.waitForLoadState("networkidle");
      if (task.operation === "updated-preview")
        await preview.getByText(`Mock-Update ${task.slug.slice(-2)} ${task.runId.slice(0, 6)}`, { exact: true }).waitFor();
      await screenshot(preview, proof, mobile ? "preview-mobile" : "preview-desktop");
      await websiteFunctions(preview, task);
      assert.deepEqual(errors, [], "BROWSER_ERRORS");
      proof.checks.push(...["navigation", "layout", "media", "functions"].map((name) => `${mobile ? "mobile" : "desktop"}_${name}`));
    } finally {
      await context.close();
    }
  }
}

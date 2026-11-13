import assert from "node:assert/strict";
import type { Browser, Page } from "playwright";
import type { BrowserTask, BrowserProof } from "./protocol.js";
import { currentVersion } from "./portal.js";
import { checkReadableLayout } from "./layout.js";
import { inspectUpdateContent } from "./update-content.js";
import { inspectUpdateVideo } from "./video-content.js";
import { inspectRequestedContent } from "./content-checks.js";
import { checkedPage, login, portal, screenshot, taskContext } from "./session.js";

export async function websiteFunctions(page: Page, task: BrowserTask): Promise<void> {
  const origin = new URL(page.url()).origin;
  const links = await page.locator("nav a").evaluateAll((items) => items.map((item) => (item as HTMLAnchorElement).href));
  assert.ok(links.length >= 4, "NAVIGATION_MISSING");
  const destinations = [...new Set(links)].filter((url) => new URL(url).origin === origin);
  assert.ok(destinations.length >= 4, "INTERNAL_PAGES_MISSING");
  const found = { filter: false, calculator: false, contact: false, details: false };
  for (const destination of destinations) {
    const response = await page.goto(destination);
    assert.equal(response?.status(), 200, "NAVIGATION_FAILED");
    assert.ok(await page.locator("h1").count(), "PAGE_HEADING_MISSING");
    assert.ok(await page.evaluate(() => [...document.images].every((image) => image.complete && image.naturalWidth > 0)), "IMAGE_FAILED");
    const filter = page.locator("#service-filter");
    if (await filter.count()) {
      found.filter = true;
      for (const [category, count] of [
        ["special", 1],
        ["standard", 2],
        ["all", 3],
      ] as const) {
        await filter.selectOption(category);
        assert.equal(await page.locator("[data-service]:visible").count(), count, "FILTER_FAILED");
      }
    }
    const details = page.locator("details").first();
    if (await details.count()) {
      found.details = true;
      const wasOpen = (await details.getAttribute("open")) !== null;
      await details.locator("summary").click();
      assert.equal((await details.getAttribute("open")) !== null, !wasOpen, "DETAILS_FAILED");
      await details.locator("summary").click();
      assert.equal((await details.getAttribute("open")) !== null, wasOpen, "DETAILS_FAILED");
    }
    const calculator = page.locator('form:has(input[name="hours"])');
    if (await calculator.count()) {
      found.calculator = true;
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
      found.contact = true;
      await contact.locator('[name="name"]').fill("Kontrollierter Test");
      await contact.locator('[name="email"]').fill("test@example.invalid");
      await contact.locator('[name="message"]').fill("Lokale Funktionsprüfung ohne Versand.");
      await contact.getByRole("button").click();
      await page.getByText(/Kontrollierter Test.*lokal/).waitFor();
    }
    await checkReadableLayout(page);
    assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), "PAGE_OVERFLOW");
  }
  assert.ok(Object.values(found).every(Boolean), "ORIGINAL_FUNCTION_MISSING");
  await page.goto(origin + "/");
}

export async function inspectPreview(browser: Browser, task: BrowserTask, proof: BrowserProof): Promise<void> {
  for (const mobile of [false, true]) {
    const context = await taskContext(browser, task, mobile);
    const errors: string[] = [];
    try {
      const page = await checkedPage(context, errors);
      let preview;
      if (task.operation === "preview" || task.operation === "review") {
        if (task.operation === "preview") {
          const denied = await page.request.get(`https://vorschau.${task.slug}.bievjucs-websites.de/`, {
            headers: { Authorization: "Bearer " + task.customerCode },
            maxRedirects: 0,
          });
          assert.equal(denied.status(), 401, "CUSTOMER_ACTIVE_BEFORE_ADMIN");
        }
        const entry = await page.request.post(portal + `/api/mock-websites/browser-tasks/${task.id}/preview-entry`, {
          data: {},
          headers: { Authorization: "MockReview " + task.reviewToken },
        });
        assert.equal(entry.status(), 200, "ADMIN_PREVIEW_ENTRY_FAILED");
        const value: unknown = await entry.json();
        assert.ok(typeof value === "object" && value !== null && "url" in value && typeof value.url === "string", "ADMIN_ENTRY_INVALID");
        const url = new URL(value.url);
        assert.equal(url.origin, `https://vorschau.${task.slug}.bievjucs-websites.de`, "ADMIN_ENTRY_ORIGIN");
        assert.equal(url.pathname, "/__preview/enter", "ADMIN_ENTRY_PATH");
        preview = page;
        await preview.goto(url.href);
      } else {
        await login(page, task);
        await currentVersion(page, task);
        const button = page.locator("#preview-button");
        await button.waitFor();
        await page.waitForFunction(() => document.querySelector("#preview-button")?.getAttribute("aria-disabled") === "false");
        [preview] = await Promise.all([context.waitForEvent("page"), button.click()]);
      }
      await preview.waitForURL(`https://vorschau.${task.slug}.bievjucs-websites.de/`);
      await preview.waitForLoadState("networkidle");
      await inspectRequestedContent(preview, task.contentChecks);
      if (task.operation === "updated-preview") {
        await inspectUpdateContent(preview, task);
        if (task.videoRequired) await inspectUpdateVideo(preview, task);
      }
      await screenshot(preview, proof, mobile ? "preview-mobile" : "preview-desktop");
      await websiteFunctions(preview, task);
      assert.deepEqual(errors, [], "BROWSER_ERRORS");
      proof.checks.push(...["navigation", "layout", "media", "functions"].map((name) => `${mobile ? "mobile" : "desktop"}_${name}`));
    } finally {
      await context.close();
    }
  }
  if (task.operation === "updated-preview") {
    proof.checks.push("uploaded_image_preserved", "job_offer_rendered");
    if (task.videoRequired) proof.checks.push("uploaded_video_preserved", "uploaded_video_playable");
  } else if (task.operation === "preview") proof.checks.push("customer_blocked_before_admin");
}

import { bookletAction, type BookletAction } from "./original-booklet-actions.js";
import { bookletZoom, type BookletZoom } from "./original-booklet-zoom.js";
import type { BookletTarget } from "./original-booklet-targets.js";
import type { Page } from "playwright";
import { performFunctionGesture } from "./function-gestures.js";

export interface BookletSpread {
  first: number;
  last: number;
  label: string;
  at: number;
}

export interface BookletObservation {
  spreads: BookletSpread[];
  actions: BookletAction[];
  zoom: BookletZoom | null;
  zoom_issue: string | null;
  returned_to: string | null;
  issue: string | null;
}

async function turn(page: Page, width: number, forward: boolean, label: string) {
  const button = page.locator(forward ? ".flip_button_right" : ".flip_button_left").first();
  for (let attempt = 0; attempt < 2; attempt++) {
    if (width === 390 && attempt && !(await button.isVisible())) {
      const viewport = page.viewportSize();
      if (!viewport) throw new Error("ORIGINAL_BOOKLET_VIEWPORT");
      await page.touchscreen.tap(viewport.width * (forward ? 0.96 : 0.04), viewport.height * 0.55);
    } else if (width === 390 && !(await button.isVisible())) {
      await performFunctionGesture(page, page.locator("body"), "drag", forward ? "85,55,15,55" : "15,55,85,55");
    } else if (width === 390) await button.tap({ timeout: 3000 });
    else if (!attempt) await button.click({ timeout: 3000 });
    else await page.keyboard.press(forward ? "ArrowRight" : "ArrowLeft");
    const changed = await page
      .waitForFunction((old) => document.querySelector<HTMLInputElement>("#currentPageIndexTextField")?.value !== old, label, { timeout: 1800 })
      .catch(() => null);
    if (changed) return;
  }
  throw new Error("ORIGINAL_BOOKLET_TURN");
}

export async function originalBooklet(
  page: Page,
  width: number,
  images: string[],
  actions: BookletTarget[],
  captureCover: () => Promise<void>,
): Promise<BookletObservation> {
  const proof: BookletObservation = { spreads: [], actions: [], zoom: null, zoom_issue: null, returned_to: null, issue: null };
  const index = page.locator("#currentPageIndexTextField");
  try {
    await index.waitFor({ state: "attached", timeout: 3000 });
    let next = 1;
    let reopenings = 0;
    while (next <= images.length) {
      const label = await index.inputValue({ timeout: 2000 });
      const match = /^(\d+)(?:-(\d+))?\/(\d+)$/u.exec(label);
      const first = Number(match?.[1]);
      const last = Number(match?.[2] ?? first);
      if (!match || Number(match[3]) !== images.length || first !== next || last < first || last > images.length)
        throw new Error("ORIGINAL_BOOKLET_ORDER");
      await page.waitForFunction(
        (urls) =>
          urls.every((url) =>
            [...document.images].some((img) => {
              if ((img.currentSrc || img.src) !== url || !img.complete || !img.naturalWidth || !img.naturalHeight) return false;
              const sheet = img.closest(".side-content");
              const box = img.getBoundingClientRect();
              if (!sheet || box.width < 1 || box.height < 1) return false;
              const hit = document.elementFromPoint(box.x + box.width / 2, box.y + box.height * 0.6);
              return hit !== null && sheet.contains(hit);
            }),
          ),
        images.slice(first - 1, last),
        { timeout: 4500 },
      );
      if (first === 1) await captureCover();
      proof.spreads.push({ first, last, label, at: Date.now() });
      for (const [index, target] of actions.entries()) {
        if (target.page < first || target.page > last) continue;
        let outcome = await bookletAction(page, width, images[target.page - 1], target, index);
        if (outcome.issue && !outcome.targets.length && reopenings < 16) {
          reopenings++;
          const separate = await page.context().newPage();
          try {
            const address = new URL(page.url());
            address.hash = "p=" + String(target.page);
            await separate.goto(address.href, { waitUntil: "domcontentloaded", timeout: 6000 });
            const retry = await bookletAction(separate, width, images[target.page - 1], target, index);
            if (!retry.issue) outcome = retry;
          } catch {
            outcome.issue = ("ORIGINAL_BOOKLET_PAGE_REOPEN: " + outcome.issue).slice(0, 400);
          } finally {
            await separate.close();
          }
        }
        proof.actions.push(outcome);
      }
      next = last + 1;
      if (next <= images.length) await turn(page, width, true, label);
    }
    if (proof.spreads.length > 1) {
      const last = proof.spreads.at(-1);
      if (!last) throw new Error("ORIGINAL_BOOKLET_ORDER");
      await turn(page, width, false, last.label);
      proof.returned_to = await index.inputValue();
      if (proof.returned_to !== proof.spreads.at(-2)?.label) throw new Error("ORIGINAL_BOOKLET_RETURN");
    }
  } catch (error) {
    proof.issue = error instanceof Error ? error.message.slice(0, 400) : "ORIGINAL_BOOKLET_INTERACTION";
  }
  try {
    proof.zoom = await bookletZoom(page, width, images);
  } catch (error) {
    proof.zoom_issue = error instanceof Error ? error.message.slice(0, 400) : "ORIGINAL_BOOKLET_ZOOM";
  }
  return proof;
}

import type { Page } from "playwright";
import type { OriginalAuditView } from "./original-types.js";
import type { OriginalSliderObservation, OriginalSliderState } from "./original-slider-types.js";

const scriptSha256 = "609197fccde18e5612cd49de960dc34efca65a80cdf0050ca642725a0ebc07e4";

export async function originalSlider(page: Page, requests: OriginalAuditView["requests"]): Promise<OriginalSliderObservation | undefined> {
  const counts = await page
    .locator(".cms4d_slider3")
    .evaluateAll((sliders) => sliders.map((slider) => slider.querySelectorAll(".slider_content > .slide").length));
  if (!counts.length) return undefined;
  if (!requests.some((entry) => entry.resource_type === "script" && entry.status === "ARCHIVED" && entry.sha256 === scriptSha256))
    throw new Error("ORIGINAL_SLIDER_UNVERIFIED_SCRIPT");
  if (counts.length > 8 || counts.some((count) => count < 1) || counts.reduce((sum, count) => sum + count, 0) > 32)
    throw new Error("ORIGINAL_SLIDER_STATE_LIMIT");
  const states: OriginalSliderState[] = [];
  for (const [slider, total] of counts.entries()) {
    const root = page.locator(".cms4d_slider3").nth(slider);
    for (let slide = 0; slide < total; slide++) {
      if (total > 1) await root.locator(".cms4d_slider3_ibtn").nth(slide).click();
      await page.waitForFunction(
        ({ slider, slide }) => {
          const root = document.querySelectorAll(".cms4d_slider3")[slider];
          const node = root?.querySelectorAll(".slider_content > .slide")[slide];
          if (!node || getComputedStyle(node).display === "none" || getComputedStyle(node).left !== "0px") return false;
          for (let parent: Element | null = node; parent; parent = parent.parentElement) {
            const style = getComputedStyle(parent);
            if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) !== 1) return false;
          }
          return true;
        },
        { slider, slide },
        { timeout: 10_000 },
      );
      const media = await root
        .locator(".slider_content > .slide")
        .nth(slide)
        .evaluate(async (node) => {
          const images = [...node.querySelectorAll("img")].filter((image) => {
            const bounds = image.getBoundingClientRect();
            return bounds.width > 0 && bounds.height > 0 && getComputedStyle(image).visibility === "visible";
          });
          await Promise.all(images.map((image) => image.decode()));
          return images.map((image) => {
            const bounds = image.getBoundingClientRect();
            return {
              url: image.currentSrc || image.src,
              alt: image.alt,
              width: Math.round(bounds.width),
              height: Math.round(bounds.height),
              natural_width: image.naturalWidth,
              natural_height: image.naturalHeight,
            };
          });
        });
      states.push({ slider, slide, total, action: total > 1 ? "CLICK_INDICATOR" : "SINGLE_SLIDE", at: Date.now(), media });
    }
  }
  await page.evaluate(() => scrollTo(0, 0));
  return { policy: 1, provider: "CMS4D_SLIDER3", script_sha256: scriptSha256, states };
}

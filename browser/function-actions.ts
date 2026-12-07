import type { Page } from "playwright";
import type { FunctionStep } from "./function-types.js";
import type { FunctionTourRunner } from "./function-cases.js";
import { interactionNumbers, performFunctionGesture } from "./function-gestures.js";

export async function performFunctionAction(
  page: Page,
  step: FunctionStep,
  tour?: FunctionTourRunner,
  download?: FunctionTourRunner,
  form?: FunctionTourRunner,
  catalog?: FunctionTourRunner,
  locations?: FunctionTourRunner,
): Promise<void> {
  if (step.kind === "resize") {
    const [width, height] = interactionNumbers(step.value, 2, 320, 1920);
    await page.setViewportSize({ width, height });
    return;
  }
  const element = page.locator("css=" + step.selector);
  const count = await element.count();
  if (count > 1) throw new Error("FUNCTION_TARGET_AMBIGUOUS");
  if (!count) throw new Error("FUNCTION_TARGET_MISSING");
  if (step.kind === "click") await element.click();
  else if (step.kind === "contextclick") await element.click({ button: "right" });
  else if (step.kind === "fill") await element.fill(step.value);
  else if (step.kind === "select") await element.selectOption(step.value);
  else if (step.kind === "check") await element.check();
  else if (step.kind === "uncheck") await element.uncheck();
  else if (step.kind === "press") await element.press(step.value);
  else if (step.kind === "hover") await element.hover();
  else if (step.kind === "drag" || step.kind === "wheel") await performFunctionGesture(page, element, step.kind, step.value);
  else if (step.kind === "tour" && tour) await tour(element, step.value);
  else if (step.kind === "download" && download) await download(element, step.value);
  else if (step.kind === "form" && form) await form(element, step.value);
  else if (step.kind === "catalog" && catalog) await catalog(element, step.value);
  else if (step.kind === "locations" && locations) await locations(element, step.value);
  else throw new Error("FUNCTION_ACTION_UNKNOWN");
}

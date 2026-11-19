import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { interactionNumbers, performFunctionGesture } from "./function-gestures.js";

import type { FunctionCase, FunctionResult, FunctionStep } from "./function-types.js";
import { functionInteractions } from "./function-types.js";
export type { FunctionCase, FunctionResult, FunctionStep } from "./function-types.js";

const interactions = new Set<string>(functionInteractions);
export type FunctionTourRunner = (target: Locator, identifier: string) => Promise<void>;
const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();

async function visible(element: Locator): Promise<boolean> {
  if (!(await element.isVisible())) return false;
  return element.evaluate((node) => {
    for (let current: Element | null = node; current; current = current.parentElement) {
      const style = getComputedStyle(current);
      if (style.visibility !== "visible" || Number(style.opacity) === 0 || current.getAttribute("aria-hidden") === "true") return false;
    }
    return true;
  });
}

async function matches(page: Page, step: FunctionStep, origin: string): Promise<boolean> {
  if (step.kind === "url") {
    const expected = new URL(step.value, origin);
    if (expected.origin !== origin) throw new Error("FUNCTION_URL_OUTSIDE_SCOPE");
    return page.url() === expected.href;
  }
  const elements = page.locator("css=" + step.selector);
  const count = await elements.count();
  if (step.kind === "count") return count === Number(step.value);
  if (step.kind === "hidden") return count === 0 || (count === 1 && !(await visible(elements)));
  if (count !== 1 || !(await visible(elements))) return false;
  if (step.kind === "visible") return true;
  if (step.kind === "text") return normalize(await elements.innerText()) === normalize(step.value);
  if (step.kind === "value") return (await elements.inputValue()) === step.value;
  if (step.kind === "attribute") return (await elements.getAttribute(step.attribute)) === step.value;
  if (step.kind === "frame") {
    const expected = new URL(step.value, origin + "/");
    if (expected.origin !== origin) throw new Error("FUNCTION_FRAME_OUTSIDE_SCOPE");
    const handle = await elements.elementHandle();
    try {
      const frame = await handle?.contentFrame();
      if (!frame || frame.url() !== expected.href) return false;
      return frame.locator("html").evaluate((node) => {
        const document = node.ownerDocument;
        return document.readyState === "complete" && !!document.body?.childElementCount;
      });
    } finally {
      await handle?.dispose();
    }
  }
  if (step.kind === "size") {
    const bounds = await elements.boundingBox();
    const [minimumWidth, maximumWidth, minimumHeight, maximumHeight] = interactionNumbers(step.value, 4, 1, 4096);
    return (
      !!bounds && minimumWidth <= bounds.width && bounds.width <= maximumWidth && minimumHeight <= bounds.height && bounds.height <= maximumHeight
    );
  }
  if (step.kind === "range") {
    const value = await elements.getAttribute(step.attribute);
    if (!value || !/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/.test(value) || !Number.isFinite(Number(value))) return false;
    const [minimum, maximum] = interactionNumbers(step.value, 2, -999_999_999, 999_999_999);
    return minimum <= Number(value) && Number(value) <= maximum;
  }
  throw new Error("FUNCTION_ASSERTION_UNKNOWN");
}

async function action(
  page: Page,
  step: FunctionStep,
  tour?: FunctionTourRunner,
  download?: FunctionTourRunner,
  form?: FunctionTourRunner,
): Promise<void> {
  if (step.kind === "resize") {
    const [width, height] = interactionNumbers(step.value, 2, 320, 1920);
    await page.setViewportSize({ width, height });
    return;
  }
  const element = page.locator("css=" + step.selector);
  if ((await element.count()) !== 1) throw new Error("FUNCTION_TARGET_AMBIGUOUS");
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
  else throw new Error("FUNCTION_ACTION_UNKNOWN");
}

export async function executeFunctionCase(
  page: Page,
  scenario: FunctionCase,
  origin: string,
  tour?: FunctionTourRunner,
  download?: FunctionTourRunner,
  form?: FunctionTourRunner,
): Promise<FunctionResult> {
  const started = performance.now();
  const viewport = page.viewportSize();
  const result: FunctionResult = {
    id: scenario.id,
    status: "FAILED",
    completed_steps: 0,
    failed_step: 0,
    error: null,
    duration_ms: 0,
  };
  try {
    const destination = new URL(scenario.path, origin + "/");
    if (destination.origin !== origin || destination.search || destination.hash) throw new Error("FUNCTION_PAGE_OUTSIDE_SCOPE");
    const response = await page.goto(destination.href);
    if (response?.status() !== 200) throw new Error("FUNCTION_PAGE_UNAVAILABLE");
    for (const step of scenario.steps) {
      if (interactions.has(step.kind)) await action(page, step, tour, download, form);
      else {
        const deadline = performance.now() + 5000;
        while (!(await matches(page, step, origin))) {
          if (performance.now() >= deadline) throw new Error("FUNCTION_EXPECTATION_FAILED");
          await setTimeout(100);
        }
      }
      if (new URL(page.url()).origin !== origin) throw new Error("FUNCTION_NAVIGATION_OUTSIDE_SCOPE");
      result.completed_steps += 1;
      result.failed_step = result.completed_steps;
    }
    result.status = "PASSED";
    result.failed_step = null;
  } catch (error) {
    const message = error instanceof Error ? error.message : "FUNCTION_EXECUTION_FAILED";
    result.error = /^FUNCTION_[A-Z_]{1,60}$/.test(message) ? message : "FUNCTION_EXECUTION_FAILED";
  }
  const finalViewport = page.viewportSize();
  if (viewport && (finalViewport?.width !== viewport.width || finalViewport.height !== viewport.height)) await page.setViewportSize(viewport);
  result.duration_ms = Math.max(0, Math.round(performance.now() - started));
  return result;
}

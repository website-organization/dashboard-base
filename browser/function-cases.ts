import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { interactionNumbers } from "./function-gestures.js";
import { performFunctionAction } from "./function-actions.js";

import type { FunctionCase, FunctionResult, FunctionStep } from "./function-types.js";
import { functionInteractions } from "./function-types.js";
import { matchesFunctionFrame, type FunctionMapContract } from "./map-frames.js";
import type { InspectionDiagnostic } from "./inspection-diagnostics.js";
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

async function matches(page: Page, step: FunctionStep, origin: string, maps: FunctionMapContract[]): Promise<boolean> {
  if (step.kind === "url") {
    const expected = new URL(step.value, origin);
    if (expected.origin !== origin) throw new Error("FUNCTION_URL_OUTSIDE_SCOPE");
    return page.url() === expected.href;
  }
  const elements = page.locator("css=" + step.selector);
  const count = await elements.count();
  if (step.kind === "count") return count === Number(step.value);
  if (count > 1) throw new Error("FUNCTION_TARGET_AMBIGUOUS");
  if (step.kind === "hidden") return count === 0 || (count === 1 && !(await visible(elements)));
  if (step.kind === "attribute") return count === 1 && (await elements.getAttribute(step.attribute)) === step.value;
  if (count !== 1 || !(await visible(elements))) return false;
  if (step.kind === "visible") return true;
  if (step.kind === "text") return normalize(await elements.innerText()) === normalize(step.value);
  if (step.kind === "value") return (await elements.inputValue()) === step.value;
  if (step.kind === "frame") {
    return matchesFunctionFrame(page, elements, step.value, origin, maps);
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

export async function executeFunctionCase(
  page: Page,
  scenario: FunctionCase,
  origin: string,
  tour?: FunctionTourRunner,
  download?: FunctionTourRunner,
  form?: FunctionTourRunner,
  maps: FunctionMapContract[] = [],
  catalog?: FunctionTourRunner,
  locations?: FunctionTourRunner,
  observe?: () => Promise<void>,
  diagnose?: (diagnostic: InspectionDiagnostic) => void,
  control?: { perform(step: FunctionStep, action: () => Promise<void>): Promise<void>; finish(): Promise<void>; dispose(): Promise<void> },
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
      if (step.selector) {
        let count: number;
        try {
          count = await page.locator("css=" + step.selector).count();
        } catch {
          throw new Error("FUNCTION_SELECTOR_INVALID");
        }
        if (count > 1 && step.kind !== "count") {
          diagnose?.({
            code: "FUNCTION_TARGET_AMBIGUOUS",
            url: page.url(),
            message: JSON.stringify({ case_id: scenario.id, step: result.completed_steps, selector: step.selector, matches: count }),
          });
          throw new Error("FUNCTION_TARGET_AMBIGUOUS");
        }
      }
      if (interactions.has(step.kind)) {
        const action = () => performFunctionAction(page, step, tour, download, form, catalog, locations);
        if (control) await control.perform(step, action);
        else await action();
      } else {
        const deadline = performance.now() + 5000;
        while (
          !(await matches(
            page,
            step,
            origin,
            maps.filter((entry) => entry.case_id === scenario.id),
          ))
        ) {
          if (performance.now() >= deadline) throw new Error("FUNCTION_EXPECTATION_FAILED");
          await setTimeout(100);
        }
      }
      if (new URL(page.url()).origin !== origin) throw new Error("FUNCTION_NAVIGATION_OUTSIDE_SCOPE");
      result.completed_steps += 1;
      result.failed_step = result.completed_steps;
    }
    await control?.finish();
    result.status = "PASSED";
    result.failed_step = null;
  } catch (error) {
    const message = error instanceof Error ? error.message : "FUNCTION_EXECUTION_FAILED";
    result.error = /^FUNCTION_[A-Z_]{1,60}$/.test(message) ? message : "FUNCTION_EXECUTION_FAILED";
  }
  await control?.dispose();
  if (observe) await observe();
  const finalViewport = page.viewportSize();
  if (viewport && (finalViewport?.width !== viewport.width || finalViewport.height !== viewport.height)) await page.setViewportSize(viewport);
  result.duration_ms = Math.max(0, Math.round(performance.now() - started));
  return result;
}

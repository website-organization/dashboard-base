import { setTimeout } from "node:timers/promises";
import type { Locator, Page } from "playwright";
import { interactionNumbers, performFunctionGesture } from "./function-gestures.js";

export interface FunctionStep {
  kind:
    | "click"
    | "fill"
    | "select"
    | "check"
    | "uncheck"
    | "press"
    | "hover"
    | "drag"
    | "wheel"
    | "tour"
    | "text"
    | "value"
    | "count"
    | "visible"
    | "hidden"
    | "attribute"
    | "range"
    | "url";
  selector: string;
  value: string;
  attribute: string;
}

export interface FunctionCase {
  id: string;
  path: string;
  description: string;
  steps: FunctionStep[];
}

export interface FunctionResult {
  id: string;
  status: "PASSED" | "FAILED";
  completed_steps: number;
  failed_step: number | null;
  error: string | null;
  duration_ms: number;
}

const interactions = new Set(["click", "fill", "select", "check", "uncheck", "press", "hover", "drag", "wheel", "tour"]);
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
  if (step.kind === "range") {
    const value = await elements.getAttribute(step.attribute);
    if (!value || !/^-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/.test(value) || !Number.isFinite(Number(value))) return false;
    const [minimum, maximum] = interactionNumbers(step.value, 2, -999_999_999, 999_999_999);
    return minimum <= Number(value) && Number(value) <= maximum;
  }
  throw new Error("FUNCTION_ASSERTION_UNKNOWN");
}

async function action(page: Page, step: FunctionStep, tour?: FunctionTourRunner): Promise<void> {
  const element = page.locator("css=" + step.selector);
  if ((await element.count()) !== 1) throw new Error("FUNCTION_TARGET_AMBIGUOUS");
  if (step.kind === "click") await element.click();
  else if (step.kind === "fill") await element.fill(step.value);
  else if (step.kind === "select") await element.selectOption(step.value);
  else if (step.kind === "check") await element.check();
  else if (step.kind === "uncheck") await element.uncheck();
  else if (step.kind === "press") await element.press(step.value);
  else if (step.kind === "hover") await element.hover();
  else if (step.kind === "drag" || step.kind === "wheel") await performFunctionGesture(page, element, step.kind, step.value);
  else if (step.kind === "tour" && tour) await tour(element, step.value);
  else throw new Error("FUNCTION_ACTION_UNKNOWN");
}

export async function executeFunctionCase(page: Page, scenario: FunctionCase, origin: string, tour?: FunctionTourRunner): Promise<FunctionResult> {
  const started = performance.now();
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
      if (interactions.has(step.kind)) await action(page, step, tour);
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
  result.duration_ms = Math.max(0, Math.round(performance.now() - started));
  return result;
}

import type { Page } from "playwright";
import { setTimeout } from "node:timers/promises";
import type { FunctionStep } from "./function-types.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";
import { gestureDifference, gestureRegion, stableGesturePixels } from "./gesture-image.js";

export interface GestureEvidence {
  action: number;
  kind: "drag" | "wheel";
  selector: string;
  value: string;
  input: "mouse" | "touch" | "wheel";
  viewport: { width: number; height: number };
  region: { x: number; y: number; width: number; height: number };
  before: Awaited<ReturnType<IterationArtifacts["write"]>>;
  after: Awaited<ReturnType<IterationArtifacts["write"]>>;
  changed_ratio: number;
}

export class IterationGestures {
  readonly evidence: GestureEvidence[] = [];
  private action = 0;

  constructor(
    private page: Page,
    private width: number,
    private artifacts: IterationArtifacts,
  ) {}

  async perform(step: FunctionStep, execute: () => Promise<void>): Promise<void> {
    const action = this.action++;
    if (step.kind !== "drag" && step.kind !== "wheel") return execute();
    try {
      await this.measure(step, execute, action);
    } catch (error) {
      if (error instanceof Error && /^FUNCTION_GESTURE_[A-Z_]+$/.test(error.message)) throw error;
      throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
    }
  }

  private async measure(step: FunctionStep, execute: () => Promise<void>, action: number): Promise<void> {
    const kind = step.kind;
    if (kind !== "drag" && kind !== "wheel") throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
    const target = this.page.locator("css=" + step.selector);
    const region = await gestureRegion(this.page, target);
    const position = await target.boundingBox();
    const beforePixels = await stableGesturePixels(this.page, region);
    const viewport = this.page.viewportSize();
    if (!viewport) throw new Error("FUNCTION_GESTURE_UNAVAILABLE");
    const screenshot = () => this.page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    const before = await this.artifacts.write(this.width, await screenshot());
    await execute();
    await setTimeout(400);
    const afterPixels = await stableGesturePixels(this.page, region);
    const after = await this.artifacts.write(this.width, await screenshot());
    const changed = gestureDifference(beforePixels, afterPixels);
    const touch = await this.page.evaluate(() => matchMedia("(pointer: coarse)").matches);
    this.evidence.push({
      action,
      kind,
      selector: step.selector,
      value: step.value,
      input: step.kind === "wheel" ? "wheel" : touch ? "touch" : "mouse",
      viewport,
      region,
      before,
      after,
      changed_ratio: changed,
    });
    const finalPosition = await target.boundingBox();
    if (!position || !finalPosition || Math.abs(position.x - finalPosition.x) > 1 || Math.abs(position.y - finalPosition.y) > 1)
      throw new Error("FUNCTION_GESTURE_SCROLLED_PAGE");
    if (changed < 0.01) throw new Error("FUNCTION_GESTURE_NO_VISIBLE_CHANGE");
  }

  finish(): Promise<void> {
    return Promise.resolve();
  }

  dispose(): Promise<void> {
    return Promise.resolve();
  }
}

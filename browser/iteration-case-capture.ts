import type { Page } from "playwright";
import { inspectFunctionPage } from "./function-context.js";
import type { IterationArtifacts } from "./iteration-artifacts.js";

export interface IterationCaseCapture {
  image: Awaited<ReturnType<IterationArtifacts["write"]>> | null;
  viewport: { width: number; height: number } | null;
  text: string;
}

export async function captureIterationCase(
  page: Page,
  width: number,
  artifacts: IterationArtifacts,
  errors: string[],
): Promise<IterationCaseCapture> {
  const capture: IterationCaseCapture = { image: null, viewport: page.viewportSize(), text: "" };
  try {
    capture.text = await page.locator("body").innerText();
    if (capture.text.length > 128_000) throw new Error("INSPECTION_TEXT_LIMIT");
    const image = await page.screenshot({ type: "jpeg", quality: 80, animations: "disabled" });
    capture.image = await artifacts.write(width, image);
    const checks = await inspectFunctionPage(page);
    if (Object.values(checks).some((status) => status !== "PASSED")) errors.push("INSPECTION_STATE_CHECKS_FAILED");
  } catch {
    capture.text = "";
    errors.push("INSPECTION_STATE_CAPTURE_FAILED");
  }
  return capture;
}

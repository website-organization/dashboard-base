import type { Locator } from "playwright";
import type { PanoramaContract } from "./panorama-types.js";
import { panoramaExternalDestination } from "./panorama-external.js";
import { openStoppedPanoramaDialog } from "./panorama-dialog-motion.js";

export async function panoramaProvenance(root: Locator, tour: PanoramaContract): Promise<"PASSED" | "NOT_REQUIRED"> {
  const expected = tour.provenance;
  if (!expected.texts.length && !expected.links.length) return "NOT_REQUIRED";
  const trigger = root.locator('[data-panorama-action="provenance"]');
  const dialog = root.locator('dialog[data-panorama-panel="provenance"]');
  const view = root.locator(".panorama-view");
  const normalize = (text: string): string => text.normalize("NFKC").replace(/\s+/gu, " ").trim();
  for (const method of ["button", "contextmenu"]) {
    await openStoppedPanoramaDialog(root, () => (method === "button" ? trigger.click() : view.click({ button: "right" })));
    await dialog.waitFor({ state: "visible" });
    const text = normalize(await dialog.innerText());
    if (expected.texts.some((value) => !text.includes(normalize(value)))) throw new Error("FUNCTION_PANORAMA_PROVENANCE_TEXT");
    for (const expectedLink of expected.links) {
      const links = await dialog.locator("a[href]").all();
      const matching: Locator[] = [];
      for (const link of links)
        if ((await link.getAttribute("href")) === expectedLink.url && normalize(await link.innerText()) === normalize(expectedLink.text))
          matching.push(link);
      if (matching.length !== 1) throw new Error("FUNCTION_PANORAMA_PROVENANCE_LINK");
      if (method === "button") await panoramaExternalDestination(root.page(), matching[0], new URL(expectedLink.url).href);
    }
    await dialog.locator("button").click();
    await dialog.waitFor({ state: "hidden" });
  }
  const observed = await view.evaluateHandle((element) => {
    const events: MouseEvent[] = [];
    element.ownerDocument.addEventListener("contextmenu", (event) => events.push(event), { capture: true, once: true });
    return events;
  });
  try {
    await view.click({ button: "right", modifiers: ["Control"] });
    const native = await observed.evaluate(
      (events) => events.length === 1 && events[0].isTrusted && events[0].ctrlKey && !events[0].defaultPrevented,
    );
    if (!native || (await dialog.isVisible())) throw new Error("FUNCTION_PANORAMA_NATIVE_CONTEXT_MENU");
    await view.press("Escape");
  } finally {
    await observed.dispose();
  }
  return "PASSED";
}

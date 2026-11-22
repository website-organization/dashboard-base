import type { Page } from "playwright";

const panels = {
  share: ".umap-control-embed button",
  about: ".umap-control-caption button",
  print: "button:has(.icon-print)",
  backgrounds: ".umap-tilelayer-control button",
};

async function labelControls(page: Page, selector: string) {
  return page.locator(selector).evaluateAll((elements) =>
    elements.map((element) => ({
      tag: element.tagName,
      title: element.getAttribute("title") ?? element.getAttribute("aria-label") ?? "",
      text: (element.textContent ?? "").trim(),
      type: element.getAttribute("type") ?? "",
      options: element instanceof HTMLSelectElement ? Array.from(element.options, (option) => option.text) : [],
      value: element instanceof HTMLInputElement || element instanceof HTMLTextAreaElement ? element.value : "",
      href: element.getAttribute("href") ?? "",
    })),
  );
}

const moreControl = "button.umap-control-more";
const toolbar = ".umap-control :is(a,button):visible";
const panel = ":is(.panel.on,dialog[open]):visible";

export async function originalMapMenus(page: Page) {
  const original = page.url();
  const result: {
    initial: Awaited<ReturnType<typeof labelControls>>;
    expanded: Awaited<ReturnType<typeof labelControls>>;
    layer_switches: { title: string; before: number; toggled: number; restored: number }[];
    panels: { name: string; offered: boolean; controls: Awaited<ReturnType<typeof labelControls>>; content: string }[];
    issues: string[];
  } = { initial: [], expanded: [], layer_switches: [], panels: [], issues: [] };
  try {
    for (const [name, selector] of Object.entries(panels)) {
      if (result.panels.length) {
        await page.goto("about:blank");
        await page.goto(original, { waitUntil: "load" });
      }
      await page.locator(".leaflet-container .leaflet-pane").first().waitFor({ state: "attached", timeout: 4000 });
      await page.locator(toolbar).first().waitFor({ timeout: 4000 });
      if (!result.panels.length) result.initial = await labelControls(page, toolbar);
      const more = page.locator(moreControl);
      if (await more.isVisible()) await more.click();
      if (!result.panels.length) result.expanded = await labelControls(page, toolbar);
      const action = page.locator(selector);
      const offered = await action.isVisible();
      const entry = { name, offered, controls: [] as Awaited<ReturnType<typeof labelControls>>, content: "" };
      result.panels.push(entry);
      if (!offered) continue;
      await action.click({ timeout: 4000 });
      const surface = page.locator(panel).last();
      await surface.waitFor({ timeout: 4000 });
      entry.controls = await labelControls(page, panel + " :is(a,button,select,input,textarea,summary):visible");
      entry.content = (await surface.innerText()).trim();
      if (!entry.controls.length && !entry.content) throw new Error("ORIGINAL_MAP_EMPTY_PANEL");
      if (name === "about") {
        const layers = surface.locator('.datalayer button[data-ref="toggle"]:visible');
        const feature = ".leaflet-overlay-pane .leaflet-interactive, .leaflet-marker-pane .leaflet-marker-icon";
        for (const button of await layers.all()) {
          const title = (await button.getAttribute("title")) ?? "";
          const before = await page.locator(feature).count();
          const changed = (count: number) =>
            page.waitForFunction(([selector, prior]) => document.querySelectorAll(String(selector)).length !== prior, [feature, count], {
              timeout: 1500,
            });
          await button.click();
          await changed(before).catch(() => undefined);
          const toggled = await page.locator(feature).count();
          await button.click();
          if (before !== toggled) await changed(toggled);
          const restored = await page.locator(feature).count();
          result.layer_switches.push({ title, before, toggled, restored });
          if (restored !== before) throw new Error("ORIGINAL_MAP_LAYER_RESTORE");
        }
      }
    }
    if (JSON.stringify(result).length > 120000) throw new Error("ORIGINAL_MAP_PANEL_SIZE");
  } catch (error) {
    result.issues.push(error instanceof Error ? error.message.slice(0, 800) : "ORIGINAL_MAP_MENU_OBSERVATION");
  }
  return result;
}

export type OriginalMapMenus = Awaited<ReturnType<typeof originalMapMenus>>;

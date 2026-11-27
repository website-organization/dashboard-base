import type { Page } from "playwright";

export interface OriginalInteractionAction {
  selector: string;
  kind: "click" | "hover" | "select" | "press" | "fill" | "unavailable";
  value: string;
}

export async function interactionTargets(page: Page): Promise<OriginalInteractionAction[]> {
  return page.evaluate(() => {
    const selector = [
      "button,input,textarea,select,summary,audio,video,canvas,[role],[onclick],[onchange],[oninput],[onmouseover]",
      "[data-action],[data-toggle],[data-tab],[data-filter],[data-target],[data-slide],[data-controller]",
      "a[href],[tabindex],[aria-controls],[aria-expanded],[aria-haspopup]",
    ].join(",");
    const actions: OriginalInteractionAction[] = [];
    for (const node of document.querySelectorAll<HTMLElement>(selector)) {
      const box = node.getBoundingClientRect();
      if (!box.width || !box.height || getComputedStyle(node).visibility !== "visible" || node.matches(":disabled")) continue;
      if (node.closest("form,.cms4d_slider3,#shadowbox_container,#sb-container") || node.matches('input[type="hidden"],input[type="password"]'))
        continue;
      const path: string[] = [];
      for (let current: Element | null = node; current && current !== document.documentElement; current = current.parentElement) {
        const siblings: Element[] = current.parentElement
          ? [...current.parentElement.children].filter((entry) => entry.tagName === current?.tagName)
          : [];
        path.unshift(`${current.tagName.toLowerCase()}:nth-of-type(${siblings.indexOf(current) + 1})`);
      }
      const address = "html > " + path.join(" > ");
      const count = actions.length;
      const fragmentLink =
        node instanceof HTMLAnchorElement &&
        (node.protocol === "javascript:" ||
          (Boolean(node.hash) && node.origin === location.origin && node.pathname === location.pathname && node.search === location.search));
      if (node instanceof HTMLSelectElement) {
        for (const option of node.options) {
          if (!option.disabled) actions.push({ selector: address, kind: "select", value: option.value });
        }
      } else if (
        node instanceof HTMLTextAreaElement ||
        (node instanceof HTMLInputElement && ["text", "search", "number", "email", "tel", "url"].includes(node.type))
      ) {
        const value =
          node instanceof HTMLInputElement && node.type === "number"
            ? node.min || "1"
            : node instanceof HTMLInputElement && node.type === "email"
              ? "test@example.invalid"
              : "Test";
        actions.push({ selector: address, kind: "fill", value }, { selector: address, kind: "fill", value: "" });
      } else if (node.matches("input[type=range],[role=slider],[role=spinbutton]")) {
        for (const value of ["Home", "End"]) actions.push({ selector: address, kind: "press", value });
      } else if (
        node.matches(
          [
            "summary,button,input[type=button],input[type=checkbox],input[type=radio],[onclick],[aria-controls],[aria-expanded]",
            "[role=button],[role=tab],[role=switch],[data-action],[data-toggle],[data-tab],[data-filter],[data-target],[data-slide]",
          ].join(","),
        ) ||
        fragmentLink ||
        (node.hasAttribute("tabindex") && node.tabIndex >= 0)
      ) {
        actions.push({ selector: address, kind: "click", value: "" });
        actions.push({ selector: address, kind: "press", value: "Enter" });
      }
      if (node.matches("[onmouseover],[aria-haspopup],[role=menuitem]")) actions.push({ selector: address, kind: "hover", value: "" });
      const interactive = ["button", "tab", "checkbox", "radio", "switch", "slider", "combobox", "menuitem", "treeitem", "searchbox"];
      const panorama = (window as unknown as Record<string, unknown>).pano;
      const delegated =
        node instanceof HTMLCanvasElement &&
        panorama &&
        typeof panorama === "object" &&
        ["getPan", "getTilt", "getFov"].every((key) => typeof (panorama as Record<string, unknown>)[key] === "function");
      if (
        actions.length === count &&
        !delegated &&
        (node.matches("input,textarea,audio,video,canvas,[onclick],[onchange],[oninput]") || interactive.includes(node.getAttribute("role") ?? ""))
      )
        actions.push({ selector: address, kind: "unavailable", value: node.tagName.toLowerCase() + ":" + (node.getAttribute("role") ?? "") });
    }
    return actions;
  });
}

export async function performOriginalInteraction(page: Page, action: OriginalInteractionAction): Promise<void> {
  if (action.kind === "unavailable") throw new Error("ORIGINAL_INTERACTION_REQUIRES_SPECIALIZED_OBSERVATION: " + action.value);
  const target = page.locator(action.selector);
  if (action.kind === "fill") await target.fill(action.value, { timeout: 2500 });
  else if (action.kind === "select") await target.selectOption(action.value, { timeout: 2500 });
  else if (action.kind === "press") await target.press(action.value, { timeout: 2500 });
  else if (action.kind === "hover") await target.hover({ timeout: 2500 });
  else if (page.viewportSize()?.width === 390) await target.tap({ timeout: 2500 });
  else await target.click({ timeout: 2500 });
  await page.evaluate(async () => {
    await new Promise<void>((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve())));
  });
}

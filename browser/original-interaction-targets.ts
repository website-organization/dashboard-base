import type { Page } from "playwright";

export interface OriginalInteractionAction {
  selector: string;
  kind: "click" | "hover" | "select" | "press" | "fill";
  value: string;
}

export async function interactionTargets(page: Page): Promise<OriginalInteractionAction[]> {
  return page.evaluate(() => {
    const selector = "button,input,select,summary,[role],[onclick],[onchange],[oninput],[onmouseover],[data-action],[data-toggle],[data-tab]";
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
      if (node instanceof HTMLSelectElement) {
        for (const option of node.options) {
          if (!option.disabled) actions.push({ selector: address, kind: "select", value: option.value });
        }
      } else if (node instanceof HTMLInputElement && ["text", "search", "number", "email", "tel", "url"].includes(node.type)) {
        const value = node.type === "number" ? node.min || "1" : node.type === "email" ? "test@example.invalid" : "Test";
        actions.push({ selector: address, kind: "fill", value }, { selector: address, kind: "fill", value: "" });
      } else if (
        node.matches(
          [
            "summary,button,input[type=button],input[type=checkbox],input[type=radio],[onclick]",
            "[role=button],[role=tab],[role=switch],[data-action],[data-toggle],[data-tab]",
          ].join(","),
        )
      ) {
        actions.push({ selector: address, kind: "click", value: "" });
        actions.push({ selector: address, kind: "press", value: "Enter" });
      }
      if (node.matches("[onmouseover],[aria-haspopup],[role=menuitem]")) actions.push({ selector: address, kind: "hover", value: "" });
    }
    return actions;
  });
}

export async function performOriginalInteraction(page: Page, action: OriginalInteractionAction): Promise<void> {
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

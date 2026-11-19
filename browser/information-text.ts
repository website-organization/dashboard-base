import type { Page } from "playwright";

export async function originalVisibleText(page: Page): Promise<string> {
  return page.evaluate(() => {
    const normalize = (value: string): string => value.normalize("NFKC").replace(/\s+/gu, " ").trim();
    const original = new Set<string>();
    for (const node of document.body.querySelectorAll("*")) {
      if (!(node instanceof HTMLElement)) continue;
      const transform = getComputedStyle(node).textTransform;
      if (!["uppercase", "lowercase"].includes(transform)) continue;
      const content = node.textContent ?? "";
      if (!content.trim() || content.length > 262144) continue;
      let expected: string;
      try {
        const language = node.closest("[lang]")?.getAttribute("lang") || undefined;
        expected = transform === "uppercase" ? content.toLocaleUpperCase(language) : content.toLocaleLowerCase(language);
      } catch {
        continue;
      }
      if (normalize(node.innerText) !== normalize(expected)) continue;
      const bounds = node.getBoundingClientRect();
      if (bounds.width <= 0 || bounds.height <= 0) continue;
      let visible = true;
      for (let parent: Element | null = node; parent; parent = parent.parentElement) {
        const style = getComputedStyle(parent);
        const hidden = style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0;
        if (hidden || parent.getAttribute("aria-hidden") === "true") visible = false;
      }
      if (visible) original.add(content);
    }
    return [document.body.innerText, ...original].join("\n");
  });
}

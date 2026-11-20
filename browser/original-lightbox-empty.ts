import type { Locator } from "playwright";

export async function emptyOriginalLightboxControl(link: Locator): Promise<{ width: number; height: number } | undefined> {
  return link.evaluate((node) => {
    const box = node.getBoundingClientRect();
    const generated = ["::before", "::after"].some((pseudo) => {
      const content = getComputedStyle(node, pseudo).content;
      return !["none", "normal", '""', "''"].includes(content);
    });
    if (
      (box.width > 0 && box.height > 0) ||
      node.children.length ||
      node.textContent?.trim() ||
      node.getAttribute("aria-label")?.trim() ||
      node.getAttribute("title")?.trim() ||
      generated
    )
      return undefined;
    return { width: Math.round(box.width), height: Math.round(box.height) };
  });
}

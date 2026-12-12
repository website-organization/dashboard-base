import type { Page } from "playwright";

export async function waitInspectionMedia(page: Page): Promise<void> {
  try {
    await page.waitForFunction(
      () => {
        const visible = (element: Element) => {
          const bounds = element.getBoundingClientRect();
          for (let current: Element | null = element; current; current = current.parentElement) {
            const style = getComputedStyle(current);
            if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) return false;
          }
          return bounds.width > 0 && bounds.height > 0;
        };
        const roots = document.querySelectorAll<HTMLElement>(
          ".website-panorama-frame, .pnlm-container, [data-panorama-fit-frame], .panorama:has(.panorama-view)",
        );
        return [...roots]
          .filter((root) => {
            const bounds = root.getBoundingClientRect();
            if (bounds.bottom <= 0 || bounds.right <= 0 || bounds.top >= innerHeight || bounds.left >= innerWidth) return false;
            for (let current: Element | null = root; current; current = current.parentElement) {
              if (getComputedStyle(current).display === "none" || getComputedStyle(current).visibility === "hidden") return false;
            }
            return true;
          })
          .every((root) => {
            if (!visible(root)) return false;
            if ([...root.querySelectorAll(".pnlm-load-box, [role=status], [aria-busy=true]")].some(visible)) return false;
            if (root.dataset.panoramaReady === "false") return false;
            const canvases = [...root.querySelectorAll("canvas")];
            const images = [...root.querySelectorAll("img")].filter(visible);
            return (
              canvases.some((canvas) => visible(canvas) && canvas.width > 0 && canvas.height > 0) ||
              images.some((image) => image.complete && image.naturalWidth > 0)
            );
          });
      },
      null,
      { timeout: 15_000 },
    );
  } catch {
    throw new Error("INSPECTION_PANORAMA_NOT_READY");
  }
}

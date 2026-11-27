import type { Page } from "playwright";

export interface FunctionMedia {
  sha256: string;
  native_width: number | null;
  native_height: number | null;
  viewport_limits?: Record<string, [number, number]>;
}

function backgroundScale(size: string, width: number, height: number, nativeWidth: number, nativeHeight: number): number {
  if (size === "auto" || size === "auto auto") return 1;
  if (size === "cover") return Math.max(width / nativeWidth, height / nativeHeight);
  if (size === "contain") return Math.min(width / nativeWidth, height / nativeHeight);
  const values = size.trim().split(/\s+/u);
  const dimension = (value: string | undefined, box: number): number | null => {
    if (!value || value === "auto") return null;
    if (/^\d+(?:\.\d+)?px$/.test(value)) return Number.parseFloat(value);
    if (/^\d+(?:\.\d+)?%$/.test(value)) return (Number.parseFloat(value) * box) / 100;
    throw new Error("FUNCTION_NATIVE_IMAGE_SIZE_UNVERIFIED");
  };
  const horizontal = dimension(values[0], width);
  const vertical = dimension(values[1], height);
  return Math.max(horizontal === null ? 0 : horizontal / nativeWidth, vertical === null ? 0 : vertical / nativeHeight) || 1;
}

export async function checkOriginalMedia(
  page: Page,
  expected: FunctionMedia[],
  images: Map<string, string>,
  failures: string[] = [],
): Promise<string[]> {
  const rendered = await page.evaluate(() => {
    const result: { url: string; width: number; height: number; background: string | null }[] = [];
    for (const node of document.querySelectorAll("*")) {
      const bounds = node.getBoundingClientRect();
      if (bounds.width <= 0 || bounds.height <= 0) continue;
      let visible = true;
      for (let current: Element | null = node; current; current = current.parentElement) {
        const style = getComputedStyle(current);
        if (style.display === "none" || style.visibility !== "visible" || Number(style.opacity) === 0) visible = false;
      }
      if (!visible) continue;
      const style = getComputedStyle(node);
      if (node instanceof HTMLImageElement && node.complete && node.naturalWidth > 0) {
        let width = bounds.width;
        let height = bounds.height;
        if (["contain", "scale-down", "cover", "none"].includes(style.objectFit)) {
          const scale =
            style.objectFit === "none"
              ? 1
              : style.objectFit === "cover"
                ? Math.max(width / node.naturalWidth, height / node.naturalHeight)
                : Math.min(width / node.naturalWidth, height / node.naturalHeight, style.objectFit === "scale-down" ? 1 : Infinity);
          width = node.naturalWidth * scale;
          height = node.naturalHeight * scale;
        }
        result.push({ url: node.currentSrc || node.src, width, height, background: null });
      }
      const sizes = style.backgroundSize.split(",");
      let index = 0;
      for (const match of style.backgroundImage.matchAll(/url\(["']?([^"')]+)["']?\)/gu)) {
        result.push({
          url: new URL(match[1], document.baseURI).href,
          width: bounds.width,
          height: bounds.height,
          background: sizes[index] ?? sizes[0] ?? "auto",
        });
        index++;
      }
      if (node instanceof HTMLVideoElement && node.poster) {
        result.push({ url: node.poster, width: bounds.width, height: bounds.height, background: null });
      }
    }
    return result;
  });
  const required = new Map(expected.map((image) => [image.sha256, image]));
  const viewport = page.viewportSize()?.width;
  const visible = new Set<string>();
  const dimensions = new Map<string, { width: number; height: number }>();
  for (const media of rendered) {
    const digest = images.get(media.url);
    if (!digest) continue;
    const original = required.get(digest);
    if (!original) continue;
    visible.add(digest);
    try {
      if (original.native_width !== null && original.native_height !== null) {
        let width = media.width;
        let height = media.height;
        if (media.background !== null) {
          let natural = dimensions.get(media.url);
          if (!natural) {
            natural = await page.evaluate(async (url) => {
              const image = new Image();
              image.src = url;
              await image.decode();
              return { width: image.naturalWidth, height: image.naturalHeight };
            }, media.url);
            dimensions.set(media.url, natural);
          }
          const factor = backgroundScale(media.background, width, height, natural.width, natural.height);
          width = natural.width * factor;
          height = natural.height * factor;
        }
        const [maximumWidth, maximumHeight] = original.viewport_limits?.[String(viewport)] ?? [original.native_width, original.native_height];
        const scale = Math.max(width / maximumWidth, height / maximumHeight);
        if (scale > 1.01) throw new Error("FUNCTION_NATIVE_IMAGE_ENLARGED");
      }
    } catch (error) {
      const reason = error instanceof Error ? error.message : "FUNCTION_NATIVE_IMAGE_SIZE_UNVERIFIED";
      failures.push(`${digest}: ${reason}: ${media.width}x${media.height}`);
    }
  }
  return [...visible];
}

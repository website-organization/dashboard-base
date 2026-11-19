import type { Frame } from "playwright";

export async function renderedMapReady(frame: Frame): Promise<boolean> {
  const ready = await frame.locator("body").evaluate((body) => {
    const visible = (node: Element): boolean => {
      const bounds = node.getBoundingClientRect();
      return bounds.width > 0 && bounds.height > 0 && getComputedStyle(node).visibility === "visible";
    };
    const canvas = body.querySelector<HTMLCanvasElement>("canvas.maplibregl-canvas");
    const marker = body.querySelector(".maplibregl-marker");
    const attribution = body.querySelector(".maplibregl-ctrl-attrib");
    const buttons = [...body.querySelectorAll(".maplibregl-ctrl-zoom-in,.maplibregl-ctrl-zoom-out")];
    if (body.ownerDocument.readyState !== "complete" || !canvas || !canvas.width || !visible(canvas) || !marker || !visible(marker)) return false;
    const view = canvas.getBoundingClientRect();
    const point = marker.getBoundingClientRect();
    return (
      !!attribution &&
      visible(attribution) &&
      /OpenStreetMap/.test(attribution.textContent ?? "") &&
      buttons.length === 2 &&
      buttons.every(visible) &&
      Math.abs(point.x + point.width / 2 - view.x - view.width / 2) < 3 &&
      Math.abs(point.bottom - view.y - view.height / 2) < 3
    );
  });
  if (!ready) return false;
  const screenshot = await frame.locator("canvas.maplibregl-canvas").screenshot({ type: "png" });
  if (screenshot.byteLength > 4 * 1024 * 1024) throw new Error("FUNCTION_MAP_IMAGE_BOUNDARY");
  return frame.page().evaluate(async (content) => {
    const bytes = Uint8Array.from(atob(content), (value) => value.charCodeAt(0));
    const image = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    try {
      const canvas = document.createElement("canvas");
      canvas.width = 64;
      canvas.height = 64;
      const context = canvas.getContext("2d");
      if (!context) return false;
      context.drawImage(image, 0, 0, 64, 64);
      const pixels = context.getImageData(0, 0, 64, 64).data;
      const colors = new Set<number>();
      let minimum = 255;
      let maximum = 0;
      for (let index = 0; index < pixels.length; index += 4) {
        const [red, green, blue, alpha] = [pixels[index], pixels[index + 1], pixels[index + 2], pixels[index + 3]];
        if (alpha !== 255) return false;
        colors.add((red >> 4) * 256 + (green >> 4) * 16 + (blue >> 4));
        const light = (red + green + blue) / 3;
        minimum = Math.min(minimum, light);
        maximum = Math.max(maximum, light);
      }
      return colors.size >= 24 && maximum - minimum >= 60;
    } finally {
      image.close();
    }
  }, screenshot.toString("base64"));
}

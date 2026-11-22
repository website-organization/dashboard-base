import type { Locator } from "playwright";

export async function modelCanvasFrame(surface: Locator, width: number): Promise<Buffer> {
  const image = await surface.evaluate(async (element, width) => {
    if (!(element instanceof HTMLCanvasElement)) throw new Error("ORIGINAL_MODEL_CANVAS_MISSING");
    const result = await new Promise<string>((resolve, reject) => {
      requestAnimationFrame(() => {
        try {
          const bounds = element.getBoundingClientRect();
          const canvas = document.createElement("canvas");
          canvas.width = width;
          canvas.height = 1000;
          const context = canvas.getContext("2d", { alpha: false });
          if (!context) throw new Error("ORIGINAL_MODEL_CANVAS_READBACK");
          window.dispatchEvent(new Event("focus"));
          context.drawImage(element, bounds.left, bounds.top, bounds.width, bounds.height);
          resolve(canvas.toDataURL("image/jpeg", 0.8));
        } catch (error) {
          reject(error instanceof Error ? error : new Error("ORIGINAL_MODEL_CANVAS_READBACK"));
        }
      });
    });
    if (result.length > 1_400_000 || !result.startsWith("data:image/jpeg;base64,")) throw new Error("ORIGINAL_MODEL_CANVAS_SIZE");
    return result.slice("data:image/jpeg;base64,".length);
  }, width);
  return Buffer.from(image, "base64");
}

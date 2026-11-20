import type { Locator } from "playwright";

export async function assertPanoramaFrame(root: Locator): Promise<void> {
  const finding = await root.locator("canvas").evaluate((canvas) => {
    const bounds = canvas.getBoundingClientRect();
    if (bounds.width < 64 || bounds.height < 64) return "SIZE";
    const points = [
      [bounds.left + 0.25, bounds.top + 0.25],
      [bounds.right - 0.25, bounds.top + 0.25],
      [bounds.right - 0.25, bounds.bottom - 0.25],
      [bounds.left + 0.25, bounds.bottom - 0.25],
    ];
    for (let node: Element | null = canvas; node; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.clipPath !== "none" || style.maskImage !== "none" || style.clip !== "auto") return "UNVERIFIED_MASK";
      const paint = /(?:paint|strict|content)/.test(style.contain);
      const clipX = paint || /^(?:hidden|clip|scroll|auto)$/.test(style.overflowX);
      const clipY = paint || /^(?:hidden|clip|scroll|auto)$/.test(style.overflowY);
      if (node !== canvas && !clipX && !clipY) continue;
      const rectangle = node.getBoundingClientRect();
      const radii = [style.borderTopLeftRadius, style.borderTopRightRadius, style.borderBottomRightRadius, style.borderBottomLeftRadius];
      const corners = radii.map((value) => {
        const values = value.split(/\s+/);
        return [values[0], values[1] ?? values[0]].map((radius, axis) =>
          radius?.endsWith("%") ? (parseFloat(radius) * (axis === 0 ? rectangle.width : rectangle.height)) / 100 : parseFloat(radius ?? "0"),
        );
      });
      const factor = Math.min(
        1,
        rectangle.width / ((corners[0]?.[0] ?? 0) + (corners[1]?.[0] ?? 0) || 1),
        rectangle.width / ((corners[3]?.[0] ?? 0) + (corners[2]?.[0] ?? 0) || 1),
        rectangle.height / ((corners[0]?.[1] ?? 0) + (corners[3]?.[1] ?? 0) || 1),
        rectangle.height / ((corners[1]?.[1] ?? 0) + (corners[2]?.[1] ?? 0) || 1),
      );
      const borders = [style.borderLeftWidth, style.borderTopWidth, style.borderRightWidth, style.borderBottomWidth].map(parseFloat);
      const left = rectangle.left + (node === canvas ? 0 : (borders[0] ?? 0));
      const top = rectangle.top + (node === canvas ? 0 : (borders[1] ?? 0));
      const right = rectangle.right - (node === canvas ? 0 : (borders[2] ?? 0));
      const bottom = rectangle.bottom - (node === canvas ? 0 : (borders[3] ?? 0));
      for (const point of points) {
        const x = point[0] ?? 0;
        const y = point[1] ?? 0;
        if ((clipX && (x < left || x > right)) || (clipY && (y < top || y > bottom))) return "RECTANGLE";
        if (node !== canvas && (!clipX || !clipY)) continue;
        for (const [index, radius] of corners.entries()) {
          const horizontalRight = index === 1 || index === 2;
          const verticalBottom = index >= 2;
          const rx = Math.max(0, (radius[0] ?? 0) * factor - (node === canvas ? 0 : (borders[horizontalRight ? 2 : 0] ?? 0)));
          const ry = Math.max(0, (radius[1] ?? 0) * factor - (node === canvas ? 0 : (borders[verticalBottom ? 3 : 1] ?? 0)));
          if (!rx || !ry) continue;
          const cx = horizontalRight ? right - rx : left + rx;
          const cy = verticalBottom ? bottom - ry : top + ry;
          if ((horizontalRight ? x > cx : x < cx) && (verticalBottom ? y > cy : y < cy)) {
            if (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 > 1) return "ROUNDED_CORNER";
          }
        }
      }
    }
    return null;
  });
  if (finding) throw new Error(`FUNCTION_PANORAMA_FRAME_CLIPPED:${finding}`);
}

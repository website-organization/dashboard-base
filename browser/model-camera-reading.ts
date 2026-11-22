import type { Page } from "playwright";

export async function modelCameraReading(page: Page): Promise<{ viewport: number; direction: number[] | null; distance: number | null }> {
  return page.evaluate(() => {
    type Vector = { x: number; y: number; z: number };
    type Viewer = HTMLElement & { getCameraOrbit?: () => { theta: number; phi: number; radius: number } };
    const viewport = window.visualViewport?.scale ?? 1;
    const viewer = document.querySelector<Viewer>("model-viewer");
    const orbit = viewer?.getCameraOrbit?.();
    if (orbit && [orbit.radius, orbit.phi, orbit.theta].every(Number.isFinite) && orbit.radius > 0) {
      const direction = [Math.sin(orbit.phi) * Math.sin(orbit.theta), Math.cos(orbit.phi), Math.sin(orbit.phi) * Math.cos(orbit.theta)];
      return { viewport, direction, distance: orbit.radius };
    }
    const host = window as Window & { c4g?: { camera_3d?: { position: Vector | null; controlCenter: Vector | null } } };
    const camera = host.c4g?.camera_3d;
    if (camera?.position && camera.controlCenter) {
      const { position, controlCenter } = camera;
      const vector = [position.x - controlCenter.x, position.y - controlCenter.y, position.z - controlCenter.z];
      const distance = Math.hypot(...vector);
      if (Number.isFinite(distance) && distance > 0) return { viewport, direction: vector.map((value) => value / distance), distance };
    }
    return { viewport, direction: null, distance: null };
  });
}

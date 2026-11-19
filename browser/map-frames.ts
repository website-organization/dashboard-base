import type { Locator, Page, Route } from "playwright";
import { record, string } from "./function-values.js";
import { renderedMapReady } from "./map-pixels.js";

export interface FunctionMapContract {
  id: string;
  case_id: string;
  frame_url: string;
  route_url: string;
}

export function mapFrameUrl(value: unknown): value is string {
  if (!string(value, 512)) return false;
  try {
    const url = new URL(value);
    if (
      url.origin !== "https://www.openstreetmap.org" ||
      url.pathname !== "/export/embed.html" ||
      url.hash ||
      url.username ||
      url.password ||
      url.port
    )
      return false;
    if ([...url.searchParams.keys()].sort().join() !== "bbox,layer,marker" || url.searchParams.get("layer") !== "mapnik") return false;
    const marker = url.searchParams.get("marker")?.split(",").map(Number);
    const bounds = url.searchParams.get("bbox")?.split(",").map(Number);
    if (marker?.length !== 2 || bounds?.length !== 4 || ![...marker, ...bounds].every(Number.isFinite)) return false;
    const [latitude, longitude] = marker;
    if (Math.abs(latitude) > 85 || Math.abs(longitude) > 179.98) return false;
    const expected = [longitude - 0.01, latitude - 0.006, longitude + 0.01, latitude + 0.006].map((entry) => Number(entry.toFixed(6)));
    return bounds.every((entry, index) => entry === expected[index]);
  } catch {
    return false;
  }
}

export function functionMaps(value: unknown, required: { url: string; caseId: string }[]): FunctionMapContract[] {
  if (!Array.isArray(value) || value.length !== required.length || value.length < 1 || value.length > 4) throw new Error("FUNCTION_MAP_PLAN_SCOPE");
  const maps = value.map((entry: unknown): FunctionMapContract => {
    const map = record(entry);
    if (Object.keys(map).sort().join() !== "case_id,frame_url,id,route_url" || !string(map.id, 64) || !/^p[0-9]{1,3}:script[0-9]{1,3}$/.test(map.id))
      throw new Error("FUNCTION_MAP_IDENTITY");
    if (!string(map.case_id, 64) || !mapFrameUrl(map.frame_url) || !string(map.route_url, 512)) throw new Error("FUNCTION_MAP_LOCATION");
    const marker = new URL(map.frame_url).searchParams.get("marker");
    const route = new URL("https://www.google.com/maps/dir/");
    route.searchParams.set("api", "1");
    route.searchParams.set("destination", marker ?? "");
    if (map.route_url !== route.href || !required.some((entry) => entry.url === map.frame_url && entry.caseId === map.case_id))
      throw new Error("FUNCTION_MAP_BINDING");
    return map as unknown as FunctionMapContract;
  });
  if (new Set(maps.map((entry) => entry.id)).size !== maps.length) throw new Error("FUNCTION_MAP_DUPLICATE");
  return maps;
}

export async function routeMapRequest(route: Route, origin: string, maps: FunctionMapContract[]): Promise<boolean> {
  const request = route.request();
  const url = new URL(request.url());
  if (!["GET", "HEAD"].includes(request.method()) || url.protocol !== "https:" || url.username || url.password || url.port) return false;
  const sources = new Set(maps.map((entry) => entry.frame_url));
  let frame;
  try {
    frame = request.frame();
  } catch {
    return false;
  }
  const parent = frame.parentFrame();
  if (!parent || new URL(parent.url()).origin !== origin) return false;
  const navigation = request.isNavigationRequest() && sources.has(url.href);
  const asset = sources.has(frame.url()) && url.origin === "https://www.openstreetmap.org" && url.pathname.startsWith("/assets/");
  const tile = sources.has(frame.url()) && url.origin === "https://tile.openstreetmap.org" && /^\/[0-9]+\/[0-9]+\/[0-9]+\.png$/.test(url.pathname);
  if (!navigation && !asset && !tile) return false;
  const headers = { ...request.headers() };
  for (const name of ["authorization", "proxy-authorization", "cookie", "cache-control", "pragma"]) delete headers[name];
  await route.continue({ headers });
  return true;
}

export async function matchesMapFrame(page: Page, target: Locator, contract: FunctionMapContract): Promise<boolean> {
  const handle = await target.elementHandle();
  try {
    const frame = await handle?.contentFrame();
    if (!frame || frame.url() !== contract.frame_url) return false;
    await frame.waitForLoadState("networkidle", { timeout: 5000 });
    const ready = await renderedMapReady(frame);
    const route = page.locator('a[href="' + contract.route_url + '"]');
    return ready && (await route.count()) === 1 && (await route.isVisible());
  } finally {
    await handle?.dispose();
  }
}

export async function matchesFunctionFrame(
  page: Page,
  target: Locator,
  value: string,
  origin: string,
  maps: FunctionMapContract[],
): Promise<boolean> {
  const map = maps.find((entry) => entry.frame_url === value);
  if (map) return matchesMapFrame(page, target, map);
  const expected = new URL(value, origin + "/");
  if (expected.origin !== origin) throw new Error("FUNCTION_FRAME_OUTSIDE_SCOPE");
  const handle = await target.elementHandle();
  try {
    const frame = await handle?.contentFrame();
    if (!frame || frame.url() !== expected.href) return false;
    return frame.locator("html").evaluate((node) => {
      const document = node.ownerDocument;
      return document.readyState === "complete" && !!document.body?.childElementCount;
    });
  } finally {
    await handle?.dispose();
  }
}

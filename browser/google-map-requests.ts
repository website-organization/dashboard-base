import type { Frame, Request, Route } from "playwright";

const acceptedGoogleRequests = new WeakMap<Request, string>();

export function isGoogleMapEmbed(address: string): boolean {
  try {
    const url = new URL(address);
    if (url.protocol !== "https:" || url.username || url.password || url.port) return false;
    if (!["maps.google.com", "www.google.com", "maps.google.de", "www.google.de"].includes(url.hostname)) return false;
    return url.pathname === "/maps/embed" || (url.pathname === "/maps" && ["embed", "svembed"].includes(url.searchParams.get("output") ?? ""));
  } catch {
    return false;
  }
}

function ownParent(frame: Frame, origin: string): boolean {
  const parent = frame.parentFrame();
  if (!parent) return false;
  try {
    return new URL(parent.url()).origin === origin;
  } catch {
    return false;
  }
}

export function canceledGoogleMapRequest(request: Request, origin: string): boolean {
  return request.failure()?.errorText === "net::ERR_ABORTED" && acceptedGoogleRequests.get(request) === origin;
}

export async function routeGoogleMapRequest(route: Route, origin: string): Promise<boolean> {
  const request = route.request();
  const url = new URL(request.url());
  const readonlyRpc =
    url.hostname === "maps.googleapis.com" &&
    [
      "/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/GetViewportInfo",
      "/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/SingleImageSearch",
      "/$rpc/google.internal.maps.mapsjs.v1.MapsJsInternalService/GetMetadata",
    ].includes(url.pathname);
  if (!["GET", "HEAD"].includes(request.method()) && !(request.method() === "POST" && readonlyRpc)) return false;
  if (url.protocol !== "https:" || url.username || url.password || url.port) return false;
  const allowed = ["google.com", "google.de", "googleapis.com", "gstatic.com", "googleusercontent.com"];
  if (!allowed.some((host) => url.hostname === host || url.hostname.endsWith("." + host))) return false;
  let frame: Frame;
  try {
    frame = request.frame();
  } catch {
    return false;
  }
  let bound = request.isNavigationRequest() && isGoogleMapEmbed(url.href) && ownParent(frame, origin);
  for (let ancestor: Frame | null = frame; ancestor && !bound; ancestor = ancestor.parentFrame()) {
    bound = isGoogleMapEmbed(ancestor.url()) && ownParent(ancestor, origin);
  }
  if (!bound) return false;
  acceptedGoogleRequests.set(request, origin);
  const headers = { ...request.headers() };
  for (const name of ["authorization", "proxy-authorization", "cookie", "cache-control", "pragma"]) delete headers[name];
  await route.continue({ headers });
  return true;
}

import { lazy, type ComponentType } from "react";

type RouteDefinition = { id: string; path: string; title: string };
const metadata = import.meta.glob<RouteDefinition[]>("./routes/*.json", { eager: true, import: "default" });
const modules = import.meta.glob<{ default: ComponentType }>("./pages/*/main.tsx");
const requests = new Map<string, Promise<{ default: ComponentType }>>();

function PendingPage() {
  return <main aria-label="Seiteninhalt" style={{ minHeight: "50vh" }} />;
}

function loadPage(id: string) {
  const existing = requests.get(id);
  if (existing) return existing;
  const request = (modules[`./pages/${id}/main.tsx`] ?? (() => Promise.resolve({ default: PendingPage })))();
  requests.set(id, request);
  void request.catch(() => requests.delete(id));
  return request;
}

export const websiteRoutes = Object.values(metadata)
  .flat()
  .map((route) => ({ ...route, Component: lazy(() => loadPage(route.id)) }));

export function routeForPath(path: string) {
  return websiteRoutes.find((route) => route.path === (path === "/" ? "/index.html" : path));
}

export function preloadRoute(path: string) {
  const route = routeForPath(path);
  return route ? loadPage(route.id) : Promise.resolve(null);
}

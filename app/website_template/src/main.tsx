import { Suspense, useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Route, Routes, useLocation } from "react-router-dom";
import { SiteLayout } from "./components/SiteLayout";
import { preloadRoute, routeForPath } from "./route-loader";

function Website() {
  const location = useLocation();
  const [shown, setShown] = useState(location);
  const [failed, setFailed] = useState(false);
  const route = routeForPath(shown.pathname);
  useEffect(() => {
    let current = true;
    void preloadRoute(location.pathname).then(
      () => {
        if (current) {
          setFailed(false);
          setShown(location);
        }
      },
      () => {
        if (current) setFailed(true);
      },
    );
    return () => {
      current = false;
    };
  }, [location]);
  useEffect(() => {
    if (route) document.title = route.title;
    if (shown.hash) requestAnimationFrame(() => document.getElementById(decodeURIComponent(shown.hash.slice(1)))?.scrollIntoView());
    else window.scrollTo(0, 0);
  }, [route, shown]);
  useEffect(() => {
    const preload = (event: Event) => {
      const link = event.target instanceof Element ? event.target.closest("a[href]") : null;
      if (!(link instanceof HTMLAnchorElement) || link.origin !== window.location.origin || link.hasAttribute("download")) return;
      void preloadRoute(link.pathname).catch(() => undefined);
    };
    for (const event of ["pointerover", "focusin", "touchstart"]) document.addEventListener(event, preload, { passive: true });
    return () => {
      for (const event of ["pointerover", "focusin", "touchstart"]) document.removeEventListener(event, preload);
    };
  }, []);
  const Component = route?.Component;
  return (
    <SiteLayout pageId={route?.id ?? ""}>
      {failed && <p role="alert">Die gewünschte Seite konnte nicht geöffnet werden. Bitte erneut versuchen.</p>}
      <Routes location={shown}>
        <Route
          path="*"
          element={
            <Suspense fallback={<main aria-label="Seiteninhalt" style={{ minHeight: "50vh" }} />}>
              {Component ? (
                <Component />
              ) : (
                <main>
                  <h1>Seite nicht gefunden</h1>
                </main>
              )}
            </Suspense>
          }
        />
      </Routes>
    </SiteLayout>
  );
}

createRoot(document.getElementById("root")!).render(
  <BrowserRouter>
    <Website />
  </BrowserRouter>,
);

import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { websiteRoutes } from "../route-loader";

export function SiteLayout({ children, pageId }: { children: ReactNode; pageId: string }) {
  return (
    <>
      <header>
        <nav aria-label="Hauptnavigation">
          {websiteRoutes.map((route) => (
            <Link key={route.id} to={route.path} aria-current={pageId === route.id ? "page" : undefined}>
              {route.title}
            </Link>
          ))}
        </nav>
      </header>
      {children}
      <footer />
    </>
  );
}

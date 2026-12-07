export function adminPreviewLink(customer: string | null, fallback: string, mobile = false): string {
  const suffix = mobile ? "&mobile=1" : "";
  if (customer) return `/api/admin/reviews/${encodeURIComponent(customer)}/open?destination=preview${suffix}`;
  return mobile ? new URL("/__preview/enter?mobile=1", fallback).href : fallback;
}

export function mobilePreviewButton(customer: string | null, fallback: string, original = false): HTMLAnchorElement {
  const link = document.createElement("a");
  link.href =
    original && customer
      ? `/api/admin/reviews/${encodeURIComponent(customer)}/open?destination=original`
      : adminPreviewLink(customer, fallback, true);
  link.textContent = original ? "Original mobil öffnen" : "Vorschau mobil öffnen";
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

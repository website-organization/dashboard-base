export function adminPreviewLink(customer: string | null, fallback: string): string {
  return customer ? `/api/admin/reviews/${encodeURIComponent(customer)}/open?destination=preview` : fallback;
}

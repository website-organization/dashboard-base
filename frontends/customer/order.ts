import { configureLiveEvents } from "../shared/live-events";
import { refreshLiveDocument } from "../shared/live-document";
import { liveView } from "../shared/live-view";

const main = document.querySelector<HTMLElement>("main[data-live-customer], main[data-live-review]");
if (!main) throw new Error("Kundenbereich nicht verfügbar.");
if (main.dataset.liveCustomer) {
  configureLiveEvents("/api/live?" + new URLSearchParams({ customer: main.dataset.liveCustomer }).toString());
}
if (main.dataset.liveReview) {
  main.addEventListener("click", (event) => {
    const button = event.target instanceof Element ? event.target.closest<HTMLButtonElement>("button[data-preview-url]") : null;
    if (button?.dataset.previewUrl) window.open(button.dataset.previewUrl, "_blank", "noopener,noreferrer");
  });
}
function edited(event: Event): void {
  const target = event.target;
  if ((target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement || target instanceof HTMLSelectElement) && target.form) {
    target.form.dataset.liveEdited = "true";
  }
}
document.addEventListener("input", edited);
document.addEventListener("change", edited);
liveView({
  element: main,
  preserveFocus: false,
  tables: [
    "customers",
    "targets",
    "customer_orders",
    "customer_subscriptions",
    "invoices",
    "payments",
    "domains",
    "portal_acceptances",
    "portal_requests",
    "website_builds",
    "update_requests",
    "jobs",
    "job_logs",
    "website_health",
    "publications",
    "offer_settings",
    "billing_settings",
    "admin_preview_settings",
  ],
  refresh: () => refreshLiveDocument(main),
});

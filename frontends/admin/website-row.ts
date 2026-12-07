import type { WebsiteRecord } from "./generated/models/WebsiteRecord";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import { cell } from "../shared/elements";
import { actionLink } from "./action-link";
import { openLead } from "./lead-details";
import { customerDetails } from "./customer-details";
import { websiteCopy } from "./website-copy";
import { websiteDeadline } from "./website-deadline";
import { describeHealth } from "./website-health";
import { websiteHosting } from "./website-hosting";
import { adminPreviewLink, mobilePreviewButton } from "./admin-preview-link";

export function websiteRow(
  row: HTMLTableRowElement,
  site: WebsiteRecord,
  view: "preview" | "live",
  targets: TargetsApi,
  customers: AdminCustomersApi,
  details: (slug: string) => Promise<void>,
): void {
  const identifier = site.target_id;
  if (identifier !== null) row.insertCell().append(actionLink(site.source_url ?? site.name, () => openLead(targets, identifier)));
  else cell(row, site.source_url);
  const url = view === "preview" ? site.preview_url : site.production_url;
  const address = row.insertCell();
  if (view === "preview" && site.customer_id && site.source_url) {
    address.append(mobilePreviewButton(site.customer_id, site.source_url, true), document.createElement("br"));
  }
  if (url) {
    const link = document.createElement("a");
    link.href = view === "preview" ? adminPreviewLink(site.customer_id, url) : url;
    link.textContent = url;
    link.target = "_blank";
    link.rel = "noopener noreferrer";
    address.append(link);
    if (view === "preview") address.append(document.createElement("br"), mobilePreviewButton(site.customer_id, url));
  }
  const identity = row.insertCell();
  const customer = site.customer_id;
  if (customer !== null) {
    identity.append(actionLink(customer, () => customerDetails(customers, customer)));
    websiteCopy(identity, site.slug, customer);
  }
  cell(row, websiteDeadline(view === "preview" ? site.demo_expires_at : site.subscription_until, view === "preview" ? "hours" : "days"));
  websiteHosting(row, site, view);
  const result = row.insertCell();
  const health = view === "preview" ? site.preview_health : site.production_health;
  result.className = health.stale ? "health-stale" : `health-${health.status.toLowerCase()}`;
  result.textContent = describeHealth(health);
  row.insertCell().append(actionLink("anzeigen", () => details(site.slug)));
}

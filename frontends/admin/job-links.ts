import type { JobRecord } from "./generated/models/JobRecord";
import type { JobClients } from "./job-dialog";
import { actionLink } from "./action-link";
import { customerDetails } from "./customer-details";
import { openLead } from "./lead-details";

export function jobLinks(clients: JobClients, job: JobRecord): HTMLElement {
  const links = document.createElement("div");
  links.className = "job-links";
  if (job.customer_id) links.append(actionLink(job.customer_name || "Kunde", () => customerDetails(clients.customers, job.customer_id || "")));
  else if (job.customer_name) links.append(document.createTextNode(job.customer_name));
  if (job.target_id) links.append(actionLink("Lead öffnen", () => openLead(clients.targets, job.target_id || 0)));
  if (job.slug && job.website_available) links.append(actionLink(job.domain || job.slug, () => clients.website(job.slug || "")));
  else if (job.review_url) {
    const review = document.createElement("a");
    review.href = job.review_url;
    review.target = "_blank";
    review.rel = "noopener noreferrer";
    review.textContent = `${job.domain || job.slug} · Vorbereitung`;
    links.append(review);
  } else if (job.slug) links.append(document.createTextNode(job.domain || job.slug));
  if (!links.childNodes.length) links.textContent = job.system ? "System" : "Zuordnung nicht mehr verfügbar";
  return links;
}

import { liveView, unchanged } from "../shared/live-view";
import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import type { TargetsApi } from "./generated/apis/TargetsApi";
import type { AdminCustomersApi } from "./generated/apis/AdminCustomersApi";
import type { PreviewDeletionApi } from "./generated/apis/PreviewDeletionApi";
import { objectDialog } from "./object-dialog";
import { objectFields } from "./object-fields";
import { actionLink } from "./action-link";
import { openLead } from "./lead-details";
import { customerDetails } from "./customer-details";
import { describeHealth } from "./website-health";
import { websiteDeadline } from "./website-deadline";
import { previewDeletion } from "./preview-deletion";
import { adminPreviewLink, mobilePreviewButton } from "./admin-preview-link";

export interface WebsiteDialogClients {
  inventory: WebsiteInventoryApi;
  targets: TargetsApi;
  customers: AdminCustomersApi;
  deletion: PreviewDeletionApi;
  changed: () => Promise<void>;
}

export async function websiteDetails(clients: WebsiteDialogClients, slug: string): Promise<void> {
  const content = document.createElement("div");
  content.textContent = "Website wird geladen …";
  const dialog = objectDialog("Website", content);
  let deletionIdentity = "";
  let deletionControls: HTMLElement | undefined;
  async function refresh(): Promise<void> {
    try {
      const response = await clients.inventory.listWebsites({ slug });
      if (!dialog.isConnected) return;
      const site = response.items.find((item) => item.slug === slug);
      if (!site) throw new Error("Website nicht mehr verfügbar.");
      if (unchanged(content, site)) return;
      content.replaceChildren(
        objectFields([
          ["Website", site.slug],
          ["Kontaktperson", site.name],
          ["URL", site.source_url],
          ["Kunden-ID", site.customer_id],
          ["Vorschaulink", site.preview_url],
          ["Vorschaufrist", websiteDeadline(site.demo_expires_at, "hours")],
          ["Vorschau endet", site.demo_expires_at ? new Date(site.demo_expires_at).toLocaleString("de-DE") : null],
          ["Vorschau-Healthcheck", describeHealth(site.preview_health)],
          ["Live", site.production_available],
          ["Live-Link", site.production_url],
          ["Abonnementfrist", websiteDeadline(site.subscription_until, "days")],
          ["Abonnement bis", site.subscription_until ? new Date(site.subscription_until).toLocaleString("de-DE") : null],
          ["Live-Healthcheck", describeHealth(site.production_health)],
          ["Vorschaustatus", site.preview_status],
          ["Veröffentlichungsstatus", site.publication_status],
          ["Buildstatus", site.build_status],
          ["Vorschauversion", site.preview_commit ? `${site.preview_commit} · ${site.preview_sequence ?? ""}` : null],
          ["Veröffentlichte Version", site.commit],
          ["Letzte Veröffentlichung", site.published_at],
          ["Live seit", site.live_published_at],
          ["Vorschau entfernt am", site.demo_retired_at],
          ["Fehler", site.error],
        ]),
      );
      const links = document.createElement("div");
      links.className = "actions";
      const identifier = site.target_id;
      if (identifier !== null) links.append(actionLink("Vollständigen Lead öffnen", () => openLead(clients.targets, identifier)));
      const customer = site.customer_id;
      if (customer !== null) links.append(actionLink("Kunde öffnen", () => customerDetails(clients.customers, customer)));
      if (site.customer_id && site.source_url) links.append(mobilePreviewButton(site.customer_id, site.source_url, true));
      for (const [title, url] of [
        ["Vorschau öffnen", site.preview_url],
        ["Live-Website öffnen", site.production_url],
      ]) {
        if (!url) continue;
        const link = document.createElement("a");
        link.href = title === "Vorschau öffnen" ? adminPreviewLink(site.customer_id, url) : url;
        link.textContent = title;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        links.append(link);
        if (title === "Vorschau öffnen") links.append(mobilePreviewButton(site.customer_id, url));
      }
      const identity = JSON.stringify([
        site.preview_url,
        site.preview_commit,
        site.preview_sequence,
        site.source_preserved_on_delete,
        site.preview_delete_status,
        site.preview_delete_job_id,
      ]);
      if (!deletionControls || identity !== deletionIdentity) {
        deletionIdentity = identity;
        deletionControls = previewDeletion(clients.deletion, site, clients.changed);
      }
      content.append(links, deletionControls);
    } catch (error) {
      if (dialog.isConnected) content.textContent = "Website konnte nicht geladen werden.";
      throw error;
    }
  }
  liveView({
    element: dialog,
    tables: ["customers", "website_builds", "domains", "website_health", "publications", "jobs", "customer_subscriptions"],
    refresh,
  });
  await refresh();
}

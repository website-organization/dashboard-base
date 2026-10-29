import type { WebsiteInventoryApi } from "./generated/apis/WebsiteInventoryApi";
import type { WebsiteHealthApi } from "./generated/apis/WebsiteHealthApi";
import type { WebsiteApprovalApi } from "./generated/apis/WebsiteApprovalApi";
import { element, onAction } from "../shared/elements";
import { describeHealth } from "./website-health";
import { previewApproval } from "./approval";
import { copyIdentifier } from "./website-copy";

export function previewReview(
  client: WebsiteInventoryApi,
  health: WebsiteHealthApi,
  approvalClient: WebsiteApprovalApi,
  changed: () => Promise<void>,
): (slug: string) => Promise<void> {
  const approval = previewApproval(approvalClient, changed);
  const details = element("#review-details");
  const password = element<HTMLInputElement>("#review-password");
  const reveal = element<HTMLButtonElement>("#review-reveal");
  let selectedSlug = "";
  let revision = 0;
  async function open(slug: string): Promise<void> {
    const requested = ++revision;
    approval.clear();
    details.hidden = true;
    selectedSlug = "";
    element("#review-health-result").textContent = "";
    element("#review-copy-result").textContent = "";
    password.value = "";
    password.type = "password";
    reveal.textContent = "Passwort anzeigen";
    const result = await client.listWebsites({ slug, pageSize: 10 });
    const credentials = result.items.find((site) => site.slug === slug);
    if (!credentials?.customer_id || !credentials.preview_url) throw new Error("Veröffentlichte Vorschau mit zugeordneter Kunden-ID erforderlich.");
    if (requested !== revision) return;
    const link = element<HTMLAnchorElement>("#review-url");
    link.href = credentials.preview_url;
    link.textContent = credentials.preview_url;
    password.value = credentials.customer_id;
    element("#review-expiry").textContent = credentials.demo_expires_at
      ? `Demo-Hostingfrist bis ${new Date(credentials.demo_expires_at).toLocaleString("de-DE", { timeZoneName: "short" })}`
      : "Demo wurde noch nicht veröffentlicht.";
    details.hidden = false;
    selectedSlug = credentials.slug;
    const record = await health.getWebsiteHealth({ slug: selectedSlug });
    if (requested === revision) {
      element("#review-health-result").textContent = describeHealth(record);
      await approval.load(selectedSlug);
    }
  }
  onAction("#review-request", async () => {
    await open(element<HTMLInputElement>("#review-slug").value.trim());
  });
  onAction("#review-reveal", () => {
    const visible = password.type === "password";
    password.type = visible ? "text" : "password";
    reveal.textContent = visible ? "Passwort verbergen" : "Passwort anzeigen";
    return Promise.resolve();
  });
  onAction("#review-copy", async () => {
    await copyIdentifier(password.value, element("#review-copy-result"));
  });
  onAction("#review-health", async () => {
    const slug = selectedSlug;
    const requested = revision;
    if (!slug) return;
    element("#review-health-result").textContent = "Prüfung läuft …";
    try {
      const record = await health.checkWebsiteHealth({ slug });
      if (requested === revision) {
        element("#review-health-result").textContent = describeHealth(record);
        await approval.load(slug);
      }
    } catch (error) {
      if (requested === revision) element("#review-health-result").textContent = "Prüfung nicht abgeschlossen.";
      throw error;
    }
  });
  return async (slug) => {
    element<HTMLInputElement>("#review-slug").value = slug;
    await open(slug);
    element("#review-request").scrollIntoView({ block: "start" });
  };
}

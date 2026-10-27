import type { WebsiteApprovalApi } from "./generated/apis/WebsiteApprovalApi";
import type { WebsiteApproval } from "./generated/models/WebsiteApproval";
import type { WebsiteManualChecks } from "./generated/models/WebsiteManualChecks";
import { element, onAction } from "../shared/elements";

const names: (keyof WebsiteManualChecks)[] = [
  "desktop_navigation",
  "desktop_layout",
  "desktop_media",
  "desktop_functions",
  "mobile_navigation",
  "mobile_layout",
  "mobile_media",
  "mobile_functions",
];

export function previewApproval(
  client: WebsiteApprovalApi,
  changed: () => Promise<void>,
): { clear: () => void; load: (slug: string) => Promise<void> } {
  let selected: WebsiteApproval | null = null;
  let revision = 0;
  const form = element<HTMLFormElement>("#preview-approval");
  const button = form.querySelector("button");
  const checked = (name: keyof WebsiteManualChecks): boolean => element<HTMLInputElement>(`#approval-${name}`).checked;
  function reset(): void {
    for (const name of [...names, "confirmed"]) element<HTMLInputElement>(`#approval-${name}`).checked = false;
  }
  function clear(): void {
    revision++;
    selected = null;
    form.hidden = true;
    reset();
    element("#approval-state").textContent = "";
    if (button) button.disabled = true;
  }
  async function load(slug: string): Promise<void> {
    const requested = ++revision;
    if (button) button.disabled = true;
    const state = await client.getWebsiteApproval({ slug });
    if (requested !== revision) return;
    if (selected?.build_id !== state.build_id || selected?.commit !== state.commit || selected?.sequence !== state.sequence) reset();
    selected = state;
    const version = state.commit ? `Stand ${state.commit.slice(0, 8)} · Veröffentlichung ${state.sequence ?? "—"}` : "Noch nicht veröffentlicht";
    const status =
      state.status === "APPROVED" && state.approved_at
        ? `Freigegeben am ${new Date(state.approved_at).toLocaleString("de-DE", { timeZoneName: "short" })}`
        : (state.reason ?? "Manuelle Desktop- und Mobilprüfung ausstehend.");
    element("#approval-state").textContent = `${version} · ${status}`;
    form.hidden = !state.can_approve;
    if (button) button.disabled = !state.can_approve;
  }
  onAction("#preview-approval", async () => {
    const state = selected;
    if (!state?.can_approve || state.build_id === null || state.commit === null || state.sequence === null) {
      throw new Error("Bitte zuerst die aktuelle Website-Version und ihren Freigabestatus laden.");
    }
    const requested = revision;
    try {
      const response = await client.approveWebsitePreview({
        slug: state.slug,
        websiteApprovalRequest: {
          build_id: state.build_id,
          commit: state.commit,
          sequence: state.sequence,
          confirmed: element<HTMLInputElement>("#approval-confirmed").checked,
          checks: {
            desktop_navigation: checked("desktop_navigation"),
            desktop_layout: checked("desktop_layout"),
            desktop_media: checked("desktop_media"),
            desktop_functions: checked("desktop_functions"),
            mobile_navigation: checked("mobile_navigation"),
            mobile_layout: checked("mobile_layout"),
            mobile_media: checked("mobile_media"),
            mobile_functions: checked("mobile_functions"),
          },
        },
      });
      if (requested !== revision) return;
      const loading = revision + 1;
      await load(state.slug);
      if (revision !== loading) return;
      await changed();
      if (revision === loading) {
        element("#notice").textContent =
          response.status === "APPROVED" ? "Vorschau für den Kunden freigegeben." : "Website-Stand bitte erneut prüfen.";
      }
    } catch (error) {
      if (requested === revision) await load(state.slug);
      throw error;
    }
  });
  clear();
  return { clear, load };
}

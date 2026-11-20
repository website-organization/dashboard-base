import type { JobsApi } from "./generated/apis/JobsApi";
import { liveView, unchanged } from "../shared/live-view";
import { objectDialog } from "./object-dialog";
import { originalFindings } from "./original-findings";
import { rebuildPlanEvidence } from "./rebuild-plan-evidence";
import { presentationGallery } from "./presentation-gallery";

export async function originalPageDialog(api: JobsApi, jobId: number, pageIndex: number, title: string): Promise<void> {
  const record = await api.getJobOriginal({ jobId, pageIndex });
  const body = document.createElement("div");
  body.className = "original-evidence";
  const identity = document.createElement("p");
  identity.textContent = `Originalseite ${pageIndex + 1} · Desktop und Mobil gesichert · ${record.findings.length} Befunde`;
  body.append(identity);
  const positions = document.createElement("p");
  positions.textContent = record.catalogue
    ? `${record.positions?.length ?? 0} Originalpositionen mit festen Kennungen und Herkunftsbelegen · Prüfung noch nicht freigegeben`
    : "Originalpositionen mit festen Kennungen wurden noch nicht zusammengeführt.";
  body.append(positions);
  const gallery = document.createElement("div");
  gallery.className = "original-gallery";
  body.append(gallery, originalFindings(record.findings));
  const plan = document.createElement("div");
  plan.append(rebuildPlanEvidence(record.rebuild_plan));
  unchanged(plan, record.rebuild_plan);
  body.append(plan);
  const panorama = document.createElement("details");
  const panoramaSummary = document.createElement("summary");
  panoramaSummary.textContent = "Schärfeprüfung der Panoramaflächen: Ergebnisse und offene Gründe";
  const panoramaEvidence = document.createElement("pre");
  const updatePanorama = (value: typeof record.panorama_quality): void => {
    panorama.hidden = !value;
    if (!unchanged(panoramaEvidence, value)) panoramaEvidence.textContent = JSON.stringify(value, null, 2);
  };
  updatePanorama(record.panorama_quality);
  panorama.append(panoramaSummary, panoramaEvidence);
  body.append(panorama);
  const inventory = document.createElement("details");
  const summary = document.createElement("summary");
  summary.textContent = "Vollständigen strukturierten Originalbestand und Browsernachweise anzeigen";
  const source = document.createElement("pre");
  source.textContent = JSON.stringify(
    { source_sha256: record.source_sha256, source: record.source, catalogue: record.catalogue, positions: record.positions, views: record.views },
    null,
    2,
  );
  inventory.append(summary, source);
  body.append(inventory);
  const dialog = objectDialog(title || `Originalseite ${pageIndex + 1}`, body);
  body.append(presentationGallery(api, dialog, jobId, pageIndex));
  liveView({
    element: dialog,
    tables: ["website_builds"],
    refresh: async () => {
      const updated = await api.getJobOriginal({ jobId, pageIndex });
      if (dialog.isConnected) updatePanorama(updated.panorama_quality);
      if (!dialog.isConnected || unchanged(plan, updated.rebuild_plan)) return;
      const opened = [...plan.querySelectorAll("details")].map((details) => details.open);
      plan.replaceChildren(rebuildPlanEvidence(updated.rebuild_plan));
      [...plan.querySelectorAll("details")].forEach((details, index) => (details.open = opened[index] ?? false));
    },
  });
  const urls: string[] = [];
  dialog.addEventListener("close", () => urls.forEach((url) => URL.revokeObjectURL(url)), { once: true });
  for (const view of record.views) {
    const blob = await api.getJobOriginalImage({ jobId, pageIndex, width: view.width });
    if (!dialog.isConnected) return;
    const url = URL.createObjectURL(blob);
    urls.push(url);
    const figure = document.createElement("figure");
    const image = document.createElement("img");
    image.src = url;
    image.width = view.width;
    image.height = 1000;
    image.alt = `Gesichertes Original auf ${view.width === 1440 ? "Desktop" : "Mobil"} · ${view.width}px`;
    const caption = document.createElement("figcaption");
    const full = document.createElement("a");
    full.href = url;
    full.target = "_blank";
    full.rel = "noopener noreferrer";
    full.textContent = `${view.width === 1440 ? "Desktop" : "Mobil"} · ${view.width}px · Vollbild öffnen`;
    caption.append(full);
    figure.append(image, caption);
    gallery.append(figure);
  }
  await Promise.all([...gallery.querySelectorAll("img")].map((image) => image.decode()));
  if (dialog.isConnected) dialog.scrollTop = 0;
}

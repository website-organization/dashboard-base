import type { E2ERunDetail } from "./generated/models/E2ERunDetail";
import { objectDialog } from "./object-dialog";
import { e2eDialogFocus } from "./e2e-dialog-focus";

export function e2eGallery(run: E2ERunDetail): HTMLElement {
  const gallery = document.createElement("div");
  gallery.className = "e2e-gallery";
  const images = run.lead?.screenshots ?? run.website?.cases.flatMap((site) => site.screenshots) ?? [];
  if (!images.length) {
    const empty = document.createElement("p");
    empty.textContent = "Für diesen Lauf sind keine Screenshots gespeichert.";
    gallery.append(empty);
  }
  for (const proof of images) {
    const figure = document.createElement("figure");
    const button = document.createElement("button");
    button.type = "button";
    button.className = "secondary";
    button.setAttribute("aria-label", `Vergrößern: ${proof.label}`);
    const image = document.createElement("img");
    image.src = proof.url;
    image.alt = proof.label;
    image.loading = "lazy";
    button.append(image);
    button.addEventListener("click", () => {
      const enlarged = document.createElement("img");
      enlarged.src = proof.url;
      enlarged.alt = proof.label;
      enlarged.className = "e2e-enlarged-image";
      const dialog = objectDialog(proof.label, enlarged);
      dialog.classList.add("e2e-image-dialog");
      e2eDialogFocus(dialog);
      dialog.addEventListener("close", () => button.focus(), { once: true });
    });
    const caption = document.createElement("figcaption");
    caption.textContent = proof.label;
    figure.append(button, caption);
    gallery.append(figure);
  }
  return gallery;
}

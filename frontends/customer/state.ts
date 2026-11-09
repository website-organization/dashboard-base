import type { PortalState } from "../admin/generated/models/PortalState";
import { germanDate, node, setText } from "./dom";
import { renderRequests } from "./requests";

let wasReady = false;

export function renderState(state: PortalState): void {
  setText(node("#customer-label"), state.customer_label);
  setText(node("#subscription-label"), state.subscription_until ? `Abonnement bis ${germanDate(state.subscription_until)}` : "Ihr Website-Bereich");
  const preview = node<HTMLAnchorElement>("#preview-button");
  preview.classList.toggle("is-ready", state.preview_available);
  preview.setAttribute("aria-disabled", String(!state.preview_available));
  if (state.preview_available && state.preview_url) {
    preview.href = state.preview_url;
    preview.target = "_blank";
    preview.rel = "noopener noreferrer";
    setText(node("span", preview), "Vorschau ansehen");
    if (!wasReady) {
      preview.classList.add("just-ready");
      window.setTimeout(() => preview.classList.remove("just-ready"), 4000);
    }
  } else {
    preview.removeAttribute("href");
    preview.removeAttribute("target");
    preview.removeAttribute("rel");
    setText(node("span", preview), state.active_request ? "Neue Vorschau entsteht" : "Vorschau wird vorbereitet");
  }
  wasReady = state.preview_available;
  setText(
    node("#preview-status"),
    state.preview_available
      ? "Ihre aktuelle Vorschau ist bereit."
      : state.active_request
        ? "Wir setzen Ihre Änderung um. Die neue Vorschau erscheint hier automatisch."
        : "Sobald Ihre Vorschau bereit ist, können Sie sie hier öffnen.",
  );
  node("#preview-progress").hidden = !state.active_request;
  const composer = node<HTMLFieldSetElement>("#composer-fields");
  composer.disabled = !state.updates_available || state.active_request;
  node("#subscription-warning").hidden = state.updates_available;
  setText(node("#composer-state"), state.active_request ? "Ihre Änderung wird gerade umgesetzt." : "");
  renderRequests(state.requests, state.csrf_token, state.updates_available && !state.active_request);
}

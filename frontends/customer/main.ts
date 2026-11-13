import { liveView } from "../shared/live-view";
import { PortalStatusApi } from "../admin/generated/apis/PortalStatusApi";
import { PortalUpdatesApi } from "../admin/generated/apis/PortalUpdatesApi";
import { ApiError } from "../admin/generated/runtime";
import { submitAcceptance } from "./acceptance";
import { submitUndo } from "./undo";
import { node, requestKey, setText } from "./dom";
import { renderState } from "./state";
import { renderFiles, selectedFiles, validateFiles } from "./uploads";
import "./base.css";
import "./layout.css";
import "./thread.css";
import "./responsive.css";
import "./acceptance.css";
import "./explainer.css";
import "./review.css";

let csrf = node<HTMLInputElement>('#composer [name="csrf_token"]').value;
const options = { csrfToken: () => csrf };
const statusApi = new PortalStatusApi(options);
const updateApi = new PortalUpdatesApi(options);
let loading: Promise<void> | undefined;
let repeat = false;
let networkError = false;

function notice(message: string): void {
  const target = node("#portal-notice");
  target.hidden = !message;
  setText(target, message);
}

async function load(): Promise<void> {
  try {
    const state = await statusApi.getCustomerPortalState();
    if (networkError) notice("");
    networkError = false;
    csrf = state.csrf_token;
    for (const field of document.querySelectorAll<HTMLInputElement>('input[name="csrf_token"]')) field.value = csrf;
    renderState(state);
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) window.location.assign("/portal/login");
    else {
      networkError = true;
      notice("Der aktuelle Stand konnte nicht geladen werden. Wir versuchen es gleich erneut.");
    }
    throw error;
  }
}

function refresh(): Promise<void> {
  if (loading) {
    repeat = true;
    return loading;
  }
  loading = (async () => {
    do {
      repeat = false;
      await load();
    } while (repeat);
  })().finally(() => {
    loading = undefined;
  });
  return loading;
}

async function submit(form: HTMLFormElement): Promise<void> {
  const button = node<HTMLButtonElement>('button[type="submit"]', form);
  if (button.disabled) return;
  try {
    const files = selectedFiles(form);
    validateFiles(files);
    const prompt = node<HTMLTextAreaElement>('[name="prompt"]', form).value.trim();
    const replyTo = form.querySelector<HTMLInputElement>('[name="reply_to"]')?.value;
    if (!prompt && !(replyTo && files.length)) throw new Error("Bitte beschreiben Sie Ihre Änderung oder beantworten Sie die Rückfrage.");
    button.disabled = true;
    button.dataset.busy = "true";
    notice("");
    await updateApi.createCustomerPortalUpdate({
      csrfToken: csrf,
      requestKey: node<HTMLInputElement>('[name="request_key"]', form).value,
      prompt,
      replyTo,
      attachments: files,
    });
    form.reset();
    node<HTMLInputElement>('[name="request_key"]', form).value = requestKey();
    renderFiles(form);
    await refresh();
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) window.location.assign("/portal/login");
    else notice(error instanceof Error ? error.message : "Die Änderung konnte nicht gespeichert werden.");
  } finally {
    delete button.dataset.busy;
    button.disabled = form.dataset.blocked === "true";
  }
}

document.addEventListener("submit", (event) => {
  if (event.target instanceof HTMLFormElement && event.target.id === "undo-preview") {
    event.preventDefault();
    void submitUndo(event.target, csrf, notice, refresh);
  }
  if (event.target instanceof HTMLFormElement && event.target.id === "accept-preview") {
    event.preventDefault();
    void submitAcceptance(event.target, csrf, notice, refresh);
  }
  if (event.target instanceof HTMLFormElement && event.target.matches("[data-request-form]")) {
    event.preventDefault();
    void submit(event.target);
  }
});
document.addEventListener("change", (event) => {
  if (event.target instanceof HTMLInputElement && event.target.name === "attachments" && event.target.form) renderFiles(event.target.form);
});
liveView({
  element: node(".portal-shell"),
  tables: [
    "customers",
    "targets",
    "website_builds",
    "update_requests",
    "portal_requests",
    "portal_uploads",
    "jobs",
    "domains",
    "invoices",
    "payments",
    "customer_subscriptions",
    "portal_acceptances",
    "website_health",
    "publications",
    "offer_settings",
    "billing_settings",
  ],
  refresh,
});
void refresh().catch(() => undefined);

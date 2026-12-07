import { MobileViewerApi, type MobileViewerRequest } from "../admin/generated/apis/MobileViewerApi";
import type { MobileInput } from "../admin/generated/models/MobileInput";
import { node, requestKey } from "./dom";
import { connectMobileFrames } from "./mobile-frames";
import { bindMobileInput } from "./mobile-input";
import "./mobile.css";

const { scope, kind, csrfToken } = document.body.dataset;
if (!scope || (kind !== "original" && kind !== "working" && kind !== "published") || !csrfToken) throw new Error("Ungültige Smartphone-Ansicht.");
const storage = "smartphone:" + location.pathname;
const navigation = performance.getEntriesByType("navigation")[0];
const previousTab = navigation && "type" in navigation && navigation.type === "reload" ? sessionStorage.getItem(storage) : null;
const tab = previousTab ?? requestKey();
sessionStorage.setItem(storage, tab);
const identity = { scope, kind, tab } as const;
const options = { csrfToken: () => csrfToken };
const api = new MobileViewerApi(options);
const releaseApi = new MobileViewerApi({ ...options, keepalive: true });
const screen = new Image(412, 839);
screen.id = "phone-screen";
screen.alt = "Bedienbare mobile Website";
screen.tabIndex = 0;
screen.hidden = true;
node("#phone-display").replaceWith(screen);
const panel = node("#phone-message");
const retry = node<HTMLButtonElement>("#phone-retry");
let generation: string | undefined;
let heartbeat = 0;
let stopFrames: (() => void) | undefined;
let sending: string | undefined;
const queue: MobileInput[] = [];

function update(action: MobileViewerRequest["action"], events?: MobileInput[]) {
  return api.updateMobileSession({ mobileViewerRequest: { ...identity, action, generation, events } });
}
function disconnect() {
  window.clearInterval(heartbeat);
  stopFrames?.();
  stopFrames = undefined;
  queue.length = 0;
  generation = undefined;
  screen.hidden = true;
  screen.removeAttribute("src");
}
function release() {
  if (generation) void releaseApi.updateMobileSession({ mobileViewerRequest: { ...identity, generation, action: "release" } }).catch(() => undefined);
  disconnect();
}
function failed(error: unknown, session: string) {
  if (generation !== session) return;
  if (stopFrames) release();
  else disconnect();
  node("#phone-status").textContent = error instanceof Error ? error.message : "Die mobile Website konnte nicht geöffnet werden.";
  panel.hidden = false;
  retry.hidden = false;
}
async function start() {
  const session = requestKey();
  generation = session;
  node("#phone-status").textContent = "Mobile Website wird geöffnet …";
  panel.hidden = false;
  retry.hidden = true;
  try {
    const result = await update("open");
    if (generation !== session) return;
    if (result.generation !== session || !result.stream) throw new Error("Die mobile Browsersitzung fehlt.");
    stopFrames = connectMobileFrames(screen, result.stream, (error) => failed(error, session));
    heartbeat = window.setInterval(() => void update("heartbeat").catch((error: unknown) => failed(error, session)), 7000);
  } catch (error) {
    failed(error, session);
  }
}
function send(event: MobileInput) {
  const session = generation;
  if (!session) return;
  if (event.type === "move" && queue.at(-1)?.type === "move") queue.pop();
  queue.push(event);
  if (sending === session) return;
  sending = session;
  void (async () => {
    try {
      while (queue.length && generation === session) await update("input", queue.splice(0, 32));
    } catch (error) {
      failed(error, session);
    } finally {
      if (sending === session) sending = undefined;
    }
  })();
}
screen.addEventListener("load", () => {
  if (!generation) return;
  screen.hidden = false;
  panel.hidden = true;
});
screen.addEventListener("error", () => {
  if (generation && screen.hasAttribute("src")) failed(new Error("Die mobile Website liefert kein Bild. Bitte erneut versuchen."), generation);
});
bindMobileInput(screen, send);
retry.addEventListener("click", () => void start());
window.addEventListener("pagehide", release);
window.addEventListener("pageshow", ({ persisted }) => {
  if (persisted) void start();
});
void start();

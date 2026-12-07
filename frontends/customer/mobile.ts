import { MobileViewerApi, type MobileViewerRequest } from "../admin/generated/apis/MobileViewerApi";
import type { MobileInput } from "../admin/generated/models/MobileInput";
import { node, requestKey } from "./dom";
import { connectMobileFrames } from "./mobile-frames";
import { bindMobileInput } from "./mobile-input";
import "./mobile.css";

const { scope, kind, csrfToken } = document.body.dataset;
if (!scope || (kind !== "original" && kind !== "working" && kind !== "published") || !csrfToken) throw new Error("Ungültige Smartphone-Ansicht.");
const storage = "smartphone:" + location.pathname;
const tab = sessionStorage.getItem(storage) ?? requestKey();
sessionStorage.setItem(storage, tab);
const identity = { scope, kind, tab } as const;
const api = new MobileViewerApi({ csrfToken: () => csrfToken });
const screen = new Image(412, 839);
screen.id = "phone-screen";
screen.alt = "Bedienbare mobile Website";
screen.tabIndex = 0;
screen.hidden = true;
node("#phone-display").replaceWith(screen);
const panel = node("#phone-message");
const retry = node<HTMLButtonElement>("#phone-retry");
const back = node<HTMLButtonElement>("#phone-back");
const end = node<HTMLButtonElement>("#phone-end");
let generation: string | undefined;
let heartbeat = 0;
let stopFrames: (() => void) | undefined;
let sending = false;
const queue: MobileInput[] = [];

function update(action: MobileViewerRequest["action"], events?: MobileInput[]) {
  return api.updateMobileSession({ mobileViewerRequest: { ...identity, action, generation, events } });
}
function showMessage(text: string, finished = false) {
  node("#phone-status").textContent = text;
  panel.hidden = false;
  retry.hidden = !finished;
  back.disabled = true;
  if (finished) {
    window.clearInterval(heartbeat);
    stopFrames?.();
    stopFrames = undefined;
    end.disabled = true;
    generation = undefined;
    queue.length = 0;
    screen.removeAttribute("src");
    screen.hidden = true;
  }
}
function failed(error: unknown) {
  showMessage(error instanceof Error ? error.message : "Die mobile Website konnte nicht geöffnet werden.", true);
}
async function start() {
  showMessage("Mobile Website wird geöffnet …");
  try {
    const result = await update("open");
    if (!result.generation || !result.stream) throw new Error("Die mobile Browsersitzung fehlt.");
    generation = result.generation;
    end.disabled = false;
    screen.hidden = false;
    stopFrames?.();
    stopFrames = connectMobileFrames(screen, result.stream, failed);
    window.clearInterval(heartbeat);
    heartbeat = window.setInterval(() => void update("heartbeat").catch(failed), 7000);
  } catch (error) {
    failed(error);
  }
}
function send(event: MobileInput) {
  if (!generation) return;
  if (event.type === "move" && queue.at(-1)?.type === "move") queue.pop();
  queue.push(event);
  if (sending) return;
  sending = true;
  void (async () => {
    try {
      while (queue.length && generation) await update("input", queue.splice(0, 32));
    } catch (error) {
      failed(error);
    } finally {
      sending = false;
    }
  })();
}
screen.addEventListener("load", () => {
  if (!generation) return;
  panel.hidden = true;
  back.disabled = false;
});
screen.addEventListener("error", () => {
  if (generation) failed(new Error("Die mobile Website liefert kein Bild. Bitte erneut versuchen."));
});
bindMobileInput(screen, send);
back.addEventListener("click", () => {
  send({ type: "back" });
  screen.focus({ preventScroll: true });
});
retry.addEventListener("click", () => void start());
end.addEventListener("click", () => {
  const release = update("release");
  showMessage("Sitzung beendet.", true);
  void release.catch(failed);
});
window.addEventListener("pagehide", () => {
  window.clearInterval(heartbeat);
  stopFrames?.();
  stopFrames = undefined;
});
window.addEventListener("pageshow", ({ persisted }) => {
  if (persisted) void start();
});
void start();

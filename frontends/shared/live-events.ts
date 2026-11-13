import type { LiveChange } from "../admin/generated/models/LiveChange";
import "./live-connection.css";

const listeners = new Set<(tables: string[]) => void>();
let connection: EventSource | undefined;
let fallback = 0;
let connected = false;
let indicator: HTMLParagraphElement | undefined;
let endpoint = "/api/live";

function signal(tables: string[] = ["*"]): void {
  for (const listener of listeners) listener(tables);
}

function status(available: boolean): void {
  connected = available;
  if (!indicator) {
    indicator = document.createElement("p");
    indicator.className = "live-connection";
    indicator.setAttribute("role", "status");
    indicator.textContent = "Live-Verbindung unterbrochen. Die Ansicht wird vorübergehend regelmäßig abgeglichen.";
    document.body.prepend(indicator);
  }
  indicator.hidden = available;
}

function decode(value: string): LiveChange {
  const data: unknown = JSON.parse(value);
  if (typeof data !== "object" || data === null || !("revision" in data) || !("tables" in data)) throw new Error("Ungültiges Ereignis");
  if (typeof data.revision !== "string" || !Array.isArray(data.tables) || !data.tables.every((table: unknown) => typeof table === "string"))
    throw new Error("Ungültiges Ereignis");
  return { revision: data.revision, tables: data.tables };
}

function open(): void {
  if (connection || !listeners.size) return;
  connection = new EventSource(endpoint);
  connection.addEventListener("open", () => {
    status(true);
    signal();
  });
  connection.addEventListener("change", (event: MessageEvent<string>) => {
    try {
      signal(decode(event.data).tables);
    } catch {
      status(false);
      signal();
    }
  });
  connection.addEventListener("session-ended", () => {
    closeLiveEvents();
    location.reload();
  });
  connection.addEventListener("error", () => status(false));
  fallback = window.setInterval(() => {
    if (!connected && !document.hidden) signal();
  }, 5000);
}

export function closeLiveEvents(): void {
  connection?.close();
  connection = undefined;
  connected = false;
  window.clearInterval(fallback);
}

export function configureLiveEvents(address: string): void {
  if (listeners.size) throw new Error("Die Live-Verbindung wurde bereits eingerichtet.");
  endpoint = address;
}

export function liveEvents(listener: (tables: string[]) => void): () => void {
  listeners.add(listener);
  open();
  return () => {
    listeners.delete(listener);
    if (!listeners.size) {
      closeLiveEvents();
      indicator?.remove();
      indicator = undefined;
    }
  };
}

window.addEventListener("pagehide", closeLiveEvents);
window.addEventListener("pageshow", () => {
  open();
  signal();
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) signal();
});
window.addEventListener("focus", () => signal());

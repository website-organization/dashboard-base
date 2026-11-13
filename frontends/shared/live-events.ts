import type { LiveChange } from "../admin/generated/models/LiveChange";
import "./live-connection.css";

const listeners = new Set<(tables: string[]) => void>();
let connection: EventSource | undefined;
let fallback = 0;
let reconnect = 0;
let connected = false;
let lastActivity = 0;
let indicator: HTMLParagraphElement | undefined;
let endpoint = "/api/live";

function signal(tables: string[] = ["*"]): void {
  for (const listener of listeners) listener(tables);
}

function status(available: boolean): void {
  connected = available;
  if (available) lastActivity = Date.now();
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
      const change = decode(event.data);
      status(true);
      signal(change.tables);
    } catch {
      status(false);
      signal();
    }
  });
  connection.addEventListener("session-ended", () => {
    closeLiveEvents();
    location.reload();
  });
  connection.addEventListener("heartbeat", () => status(true));
  const source = connection;
  source.addEventListener("error", () => {
    if (connection !== source) return;
    status(false);
    if (source.readyState === EventSource.CLOSED) {
      connection = undefined;
      reconnect = window.setTimeout(open, 1000);
    }
  });
  if (!fallback) {
    fallback = window.setInterval(() => {
      if (connected && Date.now() - lastActivity > 35000) {
        connection?.close();
        connection = undefined;
        status(false);
        open();
      }
      if (!connected && !document.hidden) signal();
    }, 5000);
  }
}

export function closeLiveEvents(): void {
  connection?.close();
  connection = undefined;
  connected = false;
  window.clearInterval(fallback);
  window.clearTimeout(reconnect);
  fallback = 0;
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

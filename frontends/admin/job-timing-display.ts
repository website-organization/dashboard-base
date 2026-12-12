import type { JobsApi } from "./generated/apis/JobsApi";
import type { JobTiming } from "./generated/models/JobTiming";
import { jobDate } from "./job-format";
import { durationSeconds, timingValues, type TimedWindow } from "./job-timing-values";

export function jobTimingDisplay(api: JobsApi, identifier: number, root: HTMLElement, refreshState?: () => Promise<void>) {
  let context: JobTiming | undefined;
  let connected = false;
  let observed = 0;
  let monotonic = performance.now();
  let fetching = false;
  let timer: number | undefined;
  let nextFetch = 0;
  const displays = new Map<HTMLElement, { window: TimedWindow; prefix: string }>();
  const durations = new Map<HTMLElement, TimedWindow>();
  function now(): number {
    return observed ? observed + performance.now() - monotonic : Date.now();
  }
  function render(element: HTMLElement, window: TimedWindow, prefix: string): void {
    const values = timingValues(window, context, now(), connected);
    const active = values?.active == null ? "Nicht überliefert" : durationSeconds(values.active);
    const paused = values?.paused == null ? "Nicht überliefert" : durationSeconds(values.paused);
    const start = window.previous_windows?.[0]?.started_at ?? window.started_at;
    const end = window.finished_at ? jobDate(window.finished_at) : window.started_at ? "Offen" : start ? "Erneuter Versuch ausstehend" : "—";
    const total = values ? durationSeconds(values.total) : "—";
    element.textContent = `${prefix}Gesamtdauer: ${total} · Aktive Bearbeitungszeit: ${active} · Pausenzeit: ${paused}`;
    element.append(document.createTextNode(` · Start: ${jobDate(start ?? null)} · Ende: ${end}`));
    element.title =
      values?.active == null
        ? "Für diesen Zeitraum sind keine vollständigen Betriebszeitnachweise vorhanden."
        : "Aktive Bearbeitungszeit beruht auf erfassten Betriebs- beziehungsweise Aktivitätsnachweisen. Gesamtdauer enthält Pausen.";
  }
  function duration(element: HTMLElement, window: TimedWindow): void {
    const start = Date.parse(window.started_at ?? "");
    const end = window.finished_at ? Date.parse(window.finished_at) : now();
    const seconds = Math.max(0, Math.floor((end - start) / 1000));
    element.textContent = Number.isFinite(seconds) ? ` · ${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}` : " · —";
    if (window.started_at && !window.finished_at) durations.set(element, window);
  }
  async function refresh(): Promise<void> {
    if (fetching || performance.now() < nextFetch) return;
    fetching = true;
    nextFetch = performance.now() + 2000;
    try {
      context = await api.getJobTiming({ jobId: identifier });
      observed = Date.parse(context.observed_at);
      monotonic = performance.now();
      connected = true;
      const stale = [...displays.values()].some((record) =>
        record.window.activities?.some(
          (activity) => activity.status === "RUNNING" && observed - Date.parse(activity.finished_at ?? activity.started_at ?? "") > 3000,
        ),
      );
      if (stale && refreshState) await refreshState();
    } catch {
      connected = false;
    } finally {
      fetching = false;
    }
  }
  function tick(): void {
    window.clearTimeout(timer);
    if (!root.isConnected || (root instanceof HTMLDetailsElement && !root.open)) return;
    if (document.hidden || root.closest("[hidden]") || !root.getClientRects().length) {
      timer = window.setTimeout(tick, 1000);
      return;
    }
    for (const [element, record] of displays) {
      if (!root.contains(element)) displays.delete(element);
      else render(element, record.window, record.prefix);
    }
    for (const [element, period] of durations) {
      if (root.contains(element)) duration(element, period);
      else durations.delete(element);
    }
    void refresh();
    timer = window.setTimeout(tick, 1000);
  }
  root.addEventListener("toggle", tick);
  function bind(element: HTMLElement, window: TimedWindow, prefix = ""): void {
    displays.set(element, { window, prefix });
    render(element, window, prefix);
  }
  return { bind, tick, duration };
}

import type { JobsApi } from "./generated/apis/JobsApi";
import type { JobTiming } from "./generated/models/JobTiming";
import { jobDate } from "./job-format";
import { durationSeconds, timingValues, type TimedWindow } from "./job-timing-values";

export function jobTimingDisplay(api: JobsApi, identifier: number, root: HTMLDetailsElement) {
  let context: JobTiming | undefined;
  let connected = false;
  let observed = 0;
  let monotonic = performance.now();
  let fetching = false;
  let timer: number | undefined;
  let nextFetch = 0;
  const displays = new Map<HTMLElement, { window: TimedWindow; prefix: string }>();
  function now(): number {
    return observed ? observed + performance.now() - monotonic : Date.now();
  }
  function render(element: HTMLElement, window: TimedWindow, prefix: string): void {
    const values = timingValues(window, context, now(), connected);
    const active = values?.active == null ? "Nicht überliefert" : durationSeconds(values.active);
    const paused = values?.paused == null ? "Nicht überliefert" : durationSeconds(values.paused);
    const end = window.finished_at ? jobDate(window.finished_at) : window.started_at ? `Jetzt (${jobDate(new Date(now()).toISOString())})` : "—";
    element.textContent = `${prefix}Laufzeit: ${active} · Pausierte Zeit: ${paused}`;
    element.append(document.createTextNode(` · Start: ${jobDate(window.started_at ?? null)} · Ende: ${end}`));
    element.title =
      values?.active == null
        ? "Für diesen Zeitraum sind keine vollständigen Betriebszeitnachweise vorhanden."
        : "Laufzeit + pausierte Zeit = Ende − Start. Auszeiten bei hartem Abbruch sind bis auf das Sekunden-Heartbeat erfasst.";
    if (values?.active == null && values) element.append(document.createTextNode(` · Gesamtzeit: ${durationSeconds(values.total)}`));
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
    } catch {
      connected = false;
    } finally {
      fetching = false;
    }
  }
  function tick(): void {
    window.clearTimeout(timer);
    if (!root.open || !root.isConnected) return;
    for (const [element, record] of displays) {
      if (!root.contains(element)) displays.delete(element);
      else render(element, record.window, record.prefix);
    }
    void refresh();
    timer = window.setTimeout(tick, 1000);
  }
  root.addEventListener("toggle", tick);
  function bind(element: HTMLElement, window: TimedWindow, prefix = ""): void {
    displays.set(element, { window, prefix });
    render(element, window, prefix);
  }
  return { bind, tick };
}

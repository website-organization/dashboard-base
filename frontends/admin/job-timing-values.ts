import type { JobTiming } from "./generated/models/JobTiming";

export type TimedWindow = { started_at?: string | null; finished_at?: string | null };
type Interval = [number, number];

function timestamp(value: string): number {
  return Math.floor(Date.parse(value) / 1000);
}

export function durationSeconds(seconds: number): string {
  return `${Math.floor(seconds / 3600)} h ${Math.floor((seconds % 3600) / 60)} min ${seconds % 60} s`;
}

function union(intervals: Interval[]): Interval[] {
  const result: Interval[] = [];
  for (const current of intervals.sort((left, right) => left[0] - right[0])) {
    const previous = result[result.length - 1];
    if (previous && current[0] <= previous[1]) previous[1] = Math.max(previous[1], current[1]);
    else if (current[1] > current[0]) result.push([...current]);
  }
  return result;
}

export function timingValues(window: TimedWindow, context: JobTiming | undefined, now: number, connected: boolean) {
  const start = timestamp(window.started_at ?? "");
  const current = Math.floor(now / 1000);
  const end = window.finished_at ? timestamp(window.finished_at) : current;
  if (!Number.isFinite(start) || !Number.isFinite(end) || end < start) return null;
  const total = end - start;
  if (!context?.tracked_from || start < timestamp(context.tracked_from)) return { total, active: null, paused: null };
  const observed = timestamp(context.observed_at);
  const online = union(
    context.online.map(
      (entry): Interval => [Math.max(start, timestamp(entry.start)), Math.min(end, entry.live && connected ? current : timestamp(entry.end))],
    ),
  );
  const pauses = union(
    context.paused.map(
      (entry): Interval => [Math.max(start, timestamp(entry.start)), Math.min(end, entry.live ? Math.max(current, observed) : timestamp(entry.end))],
    ),
  );
  let active = 0;
  for (const [left, right] of online) {
    active += right - left;
    for (const [pauseStart, pauseEnd] of pauses) active -= Math.max(0, Math.min(right, pauseEnd) - Math.max(left, pauseStart));
  }
  const activeSeconds = Math.min(total, Math.max(0, active));
  return { total, active: activeSeconds, paused: total - activeSeconds };
}

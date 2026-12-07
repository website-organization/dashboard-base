import type { JobPipelineAction } from "./generated/models/JobPipelineAction";
import type { JobTiming } from "./generated/models/JobTiming";

export type TimedWindow = {
  started_at?: string | null;
  finished_at?: string | null;
  activities?: JobPipelineAction[] | null;
  previous_windows?: TimedWindow[];
  retry_generation?: number;
  aggregate_phases?: boolean;
  phase_round?: number;
  phase_index?: number;
};
type Interval = [number, number];

function timestamp(value: string): number {
  return Date.parse(value) / 1000;
}

export function durationSeconds(seconds: number): string {
  const whole = Math.max(0, Math.floor(seconds));
  return `${Math.floor(whole / 3600)} h ${Math.floor((whole % 3600) / 60)} min ${whole % 60} s`;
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

function measuredTimingValues(
  window: TimedWindow,
  context: JobTiming | undefined,
  now: number,
  connected: boolean,
): { total: number; active: number | null; paused: number | null } | null {
  if (!window.started_at && !window.previous_windows?.length && (window.retry_generation ?? 0) > 0) return { total: 0, active: 0, paused: 0 };
  if (window.previous_windows?.length) {
    const values = [...window.previous_windows, { ...window, previous_windows: undefined }]
      .map((entry) => measuredTimingValues(entry, context, now, connected))
      .filter((entry) => entry !== null);
    return {
      total: values.reduce((sum, entry) => sum + entry.total, 0),
      active: values.some((entry) => entry.active === null) ? null : values.reduce((sum, entry) => sum + (entry.active ?? 0), 0),
      paused: values.some((entry) => entry.paused === null) ? null : values.reduce((sum, entry) => sum + (entry.paused ?? 0), 0),
    };
  }
  const start = timestamp(window.started_at ?? "");
  const current = now / 1000;
  const end = window.finished_at ? timestamp(window.finished_at) : current;
  if (!Number.isFinite(start) || !Number.isFinite(end) || end < start) return null;
  const total = end - start;
  if (window.activities === null) return { total, active: null, paused: null };
  if (window.activities) {
    const observations = window.activities
      .filter((entry) => entry.status === "RUNNING")
      .map((entry) => timestamp(entry.finished_at ?? entry.started_at ?? ""))
      .filter(Number.isFinite);
    const latest = Math.max(...observations);
    const observedEnd = !window.finished_at && connected && current >= latest && current - latest <= 3 ? Math.min(end, latest) : end;
    const measuredTotal = Math.max(0, observedEnd - start);
    const intervals = union(
      window.activities.map((entry): Interval => {
        const observed = timestamp(entry.finished_at ?? entry.started_at ?? "");
        return [Math.max(start, timestamp(entry.started_at ?? "")), Math.min(observedEnd, observed)];
      }),
    );
    const active = Math.min(
      measuredTotal,
      intervals.reduce((sum, [left, right]) => sum + right - left, 0),
    );
    return { total: measuredTotal, active, paused: measuredTotal - active };
  }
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

export function timingValues(
  window: TimedWindow,
  context: JobTiming | undefined,
  now: number,
  connected: boolean,
): { total: number; active: number | null; paused: number | null } | null {
  if (window.phase_index !== undefined && context?.phase_windows) {
    const phase = context.phase_windows.find(
      (phase) => phase.phase === window.phase_index && (window.phase_round === undefined || phase.round === window.phase_round),
    );
    if (phase) return timingValues(phase, context, now, connected);
  }
  if (window.aggregate_phases && context?.phase_windows) {
    const values = context.phase_windows
      .filter((phase) => window.phase_round === undefined || phase.round === window.phase_round)
      .map((phase) => timingValues(phase, context, now, connected))
      .filter((entry) => entry !== null);
    return {
      total: values.reduce((sum, entry) => sum + entry.total, 0),
      active: values.some((entry) => entry.active === null) ? null : values.reduce((sum, entry) => sum + (entry.active ?? 0), 0),
      paused: values.some((entry) => entry.paused === null) ? null : values.reduce((sum, entry) => sum + (entry.paused ?? 0), 0),
    };
  }
  const values = measuredTimingValues(window, context, now, connected);
  if (!values) return null;
  const total = Math.floor(values.total);
  const active = values.active === null ? null : Math.floor(values.active);
  return { total, active, paused: active === null ? null : total - active };
}
